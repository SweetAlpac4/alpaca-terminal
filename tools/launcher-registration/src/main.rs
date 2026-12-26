use std::env;
use std::ffi::CString;
use std::fs::{self, DirBuilder, File, OpenOptions};
use std::io::{self, Read, Write};
use std::os::fd::{AsRawFd, RawFd};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::{DirBuilderExt, MetadataExt, OpenOptionsExt, symlink};
use std::path::{Path, PathBuf};
use std::process::{self, Command};

#[cfg(not(all(target_os = "linux", target_arch = "x86_64")))]
compile_error!("the launcher pilot targets x86-64 Linux");

// Linux x86-64. File descriptors pin the directories even if a pathname moves.
const O_DIRECTORY: i32 = 0o200000;
const O_NOFOLLOW: i32 = 0o400000;
const O_NONBLOCK: i32 = 0o4000;
const LOCK_EX: i32 = 2;
const LOCK_NB: i32 = 4;
const X_OK: i32 = 1;

unsafe extern "C" {
    fn flock(fd: RawFd, operation: i32) -> i32;
    fn geteuid() -> u32;
    fn access(path: *const std::ffi::c_char, mode: i32) -> i32;
}

const APP_ID: &str = "io.github.SweetAlpac4.AlpacaTerminal";
const DESKTOP: &str = "io.github.SweetAlpac4.AlpacaTerminal.desktop";
const STAGE: &str = ".alpaca-terminal-registration";
const MAX_ENTRY: usize = 65536;

fn invalid(message: &str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, message)
}

struct Directory {
    path: PathBuf,
    file: Option<File>,
}

impl Directory {
    fn open(path: &Path, create: bool, nofollow: bool) -> io::Result<Self> {
        if create {
            fs::create_dir_all(path)?;
        }
        let flags = O_DIRECTORY | if nofollow { O_NOFOLLOW } else { 0 };
        match OpenOptions::new().read(true).custom_flags(flags).open(path) {
            Ok(file) => Ok(Self {
                path: PathBuf::from(format!("/proc/{}/fd/{}", process::id(), file.as_raw_fd())),
                file: Some(file),
            }),
            Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(Self {
                path: path.to_owned(),
                file: None,
            }),
            Err(err) => Err(err),
        }
    }

    fn lock(&self, flags: i32) -> io::Result<()> {
        let fd = self
            .file
            .as_ref()
            .ok_or_else(|| invalid("directory does not exist"))?
            .as_raw_fd();
        // SAFETY: self owns this open descriptor throughout the call.
        if unsafe { flock(fd, flags) } == 0 {
            Ok(())
        } else {
            Err(io::Error::last_os_error())
        }
    }

    fn sync(&self) -> io::Result<()> {
        self.file
            .as_ref()
            .ok_or_else(|| invalid("directory does not exist"))?
            .sync_all()
    }
}

fn read_entry(path: &Path) -> io::Result<Option<Vec<u8>>> {
    let file = match OpenOptions::new()
        .read(true)
        .custom_flags(O_NOFOLLOW | O_NONBLOCK)
        .open(path)
    {
        Ok(file) => file,
        Err(err) if err.kind() == io::ErrorKind::NotFound => return Ok(None),
        Err(err) => return Err(err),
    };
    if !file.metadata()?.is_file() {
        return Err(invalid("desktop entry is not a regular file"));
    }
    let mut data = Vec::new();
    file.take(MAX_ENTRY as u64 + 1).read_to_end(&mut data)?;
    if data.len() > MAX_ENTRY {
        return Err(invalid("desktop entry exceeds 65536 bytes"));
    }
    Ok(Some(data))
}

fn matches_link(path: &Path, target: &Path) -> io::Result<bool> {
    match fs::read_link(path) {
        Ok(actual) if actual.as_os_str() == target.as_os_str() => Ok(true),
        Err(err) if err.kind() == io::ErrorKind::NotFound => Ok(false),
        _ => Err(invalid("registration link differs from this prefix")),
    }
}

fn stage(apps: &Directory, create: bool) -> io::Result<Directory> {
    let path = apps.path.join(STAGE);
    if create {
        match DirBuilder::new().mode(0o700).create(&path) {
            Ok(()) => (),
            Err(err) if err.kind() == io::ErrorKind::AlreadyExists => (),
            Err(err) => return Err(err),
        }
    }
    let stage = Directory::open(&path, false, true)?;
    if let Some(file) = &stage.file {
        let info = file.metadata()?;
        // SAFETY: geteuid has no arguments or caller-owned state.
        if info.uid() != unsafe { geteuid() } || info.mode() & 0o7777 != 0o700 {
            return Err(invalid("registration staging directory is not private"));
        }
        for entry in fs::read_dir(&stage.path)? {
            if entry?.file_name() != DESKTOP {
                return Err(invalid(
                    "registration staging directory contains unfamiliar files",
                ));
            }
        }
    }
    Ok(stage)
}

fn remove_stage(stage: &Directory, apps: &Directory, expected: &[u8]) -> io::Result<()> {
    let path = stage.path.join(DESKTOP);
    if let Some(data) = read_entry(&path)? {
        if !expected.starts_with(&data) {
            return Err(invalid("staged entry differs from this prefix"));
        }
        fs::remove_file(&path)?;
    }
    fs::remove_dir(apps.path.join(STAGE))
}

fn executable(path: &Path) -> io::Result<bool> {
    let name = CString::new(path.as_os_str().as_bytes())?;
    // SAFETY: name is NUL terminated and remains live through the call.
    Ok(path.is_file() && unsafe { access(name.as_ptr(), X_OK) } == 0)
}

fn validate(path: &Path) -> io::Result<()> {
    if Command::new("desktop-file-validate")
        .arg(path)
        .status()?
        .success()
    {
        Ok(())
    } else {
        Err(invalid("desktop-file-validate rejected staged entry"))
    }
}

fn register(install: bool, prefix: &Path) -> io::Result<()> {
    // SAFETY: geteuid has no arguments or caller-owned state.
    if unsafe { geteuid() } == 0 {
        return Err(invalid("run as a desktop user without sudo"));
    }
    let home = env::var_os("HOME")
        .map(PathBuf::from)
        .ok_or_else(|| invalid("HOME must be set"))?;
    let root = prefix.canonicalize()?;
    if root == Path::new("/")
        || !root
            .as_os_str()
            .as_bytes()
            .iter()
            .all(|byte| byte.is_ascii_alphanumeric() || b"_./+-".contains(byte))
    {
        return Err(invalid(
            "use a private prefix with simple path components and no spaces",
        ));
    }
    let exe = root.join("bin/alpaca-terminal");
    let icon = root.join(format!("share/icons/hicolor/256x256/apps/{APP_ID}.png"));
    let template = read_entry(&root.join("share/applications").join(DESKTOP))?
        .ok_or_else(|| invalid("private app prefix has no desktop template"))?;
    let text = std::str::from_utf8(&template)
        .map_err(|_| invalid("desktop template is not UTF-8"))?
        .replace("\r\n", "\n")
        .replace('\r', "\n")
        .replace("Exec=alpaca-terminal", &format!("Exec={}", exe.display()))
        .replace(
            &format!("Icon={APP_ID}"),
            &format!("Icon={}", icon.display()),
        )
        .replace("DBusActivatable=true", "DBusActivatable=false");
    let entry = text.as_bytes();
    if entry.len() > MAX_ENTRY {
        return Err(invalid("generated desktop entry is too large"));
    }
    if install
        && (exe.is_symlink()
            || icon.is_symlink()
            || !executable(&exe)?
            || !icon.is_file()
            || !text.contains(&format!("Exec={} ", exe.display())))
    {
        return Err(invalid("incomplete private app prefix"));
    }

    let xdg = env::var_os("XDG_DATA_HOME").filter(|path| !path.is_empty());
    if !home.is_absolute()
        || xdg
            .as_ref()
            .is_some_and(|path| !Path::new(path).is_absolute())
    {
        return Err(invalid("HOME and XDG_DATA_HOME must be absolute"));
    }
    let home = Directory::open(&home, false, false)?;
    home.lock(LOCK_EX)?;
    let local = Directory::open(&home.path.join(".local"), install, true)?;
    let bin = Directory::open(&local.path.join("bin"), install, true)?;
    let data = match xdg {
        Some(path) => Directory::open(Path::new(&path), install, false)?,
        None => Directory::open(&local.path.join("share"), install, true)?,
    };
    let apps = Directory::open(&data.path.join("applications"), install, true)?;
    if apps.file.is_some() {
        apps.lock(LOCK_EX | LOCK_NB)?;
    }
    let link = bin.path.join("alpaca-terminal");
    let desktop = apps.path.join(DESKTOP);
    // The old template owns only the original name, even if a different
    // program named alpy happens to exist in the same directory.
    let mut commands = vec![link];
    if text.lines().any(|line| line == "Name=ALpy") {
        commands.push(bin.path.join("alpy"));
    }
    let mut linked = Vec::new();
    for path in &commands {
        if matches_link(path, &exe)? {
            linked.push(path);
        }
    }
    let existing = read_entry(&desktop)?;
    if existing.as_deref().is_some_and(|data| data != entry) {
        return Err(invalid("desktop entry differs from this prefix"));
    }
    if !linked.is_empty() && existing.is_none() {
        return Err(invalid(
            "link has no matching desktop entry in this data directory",
        ));
    }
    if install && linked.len() == commands.len() {
        return Err(invalid("registration is already installed"));
    }

    let staged = stage(&apps, false)?;
    if staged.file.is_some() {
        remove_stage(&staged, &apps, entry)?;
    }
    if install {
        if existing.is_none() {
            let staged = stage(&apps, true)?;
            let path = staged.path.join(DESKTOP);
            let mut file = File::create_new(&path)?;
            file.write_all(entry)?;
            file.sync_all()?;
            drop(file);
            if let Err(err) = validate(&path) {
                remove_stage(&staged, &apps, entry)?;
                return Err(err);
            }
            fs::hard_link(&path, &desktop)?;
            apps.sync()?;
            remove_stage(&staged, &apps, entry)?;
        } else {
            validate(&desktop)?;
        }
        apps.sync()?;
        for path in &commands {
            if !linked.contains(&path) {
                symlink(&exe, path)?;
                bin.sync()?;
            }
        }
    } else {
        if existing.is_none() && staged.file.is_none() {
            return Err(invalid("there is no matching registration"));
        }
        for path in linked.iter().rev() {
            if matches_link(path, &exe)? {
                fs::remove_file(path)?;
                bin.sync()?;
            }
        }
        if existing.is_some() {
            if read_entry(&desktop)?.as_deref() != Some(entry) {
                return Err(invalid("desktop entry changed during removal"));
            }
            fs::remove_file(&desktop)?;
        }
        apps.sync()?;
    }
    Ok(())
}

fn main() -> process::ExitCode {
    let args: Vec<_> = env::args_os().skip(1).collect();
    let result = match args.as_slice() {
        [action, prefix] if action == "install" || action == "uninstall" => {
            register(action == "install", Path::new(prefix))
        }
        _ => Err(invalid("usage: alpaca-launcher {install|uninstall} PREFIX")),
    };
    match result {
        Ok(()) => process::ExitCode::SUCCESS,
        Err(err) => {
            eprintln!("alpaca-launcher: {err}");
            process::ExitCode::from(2)
        }
    }
}
