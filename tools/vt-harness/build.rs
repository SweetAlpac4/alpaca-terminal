use std::{env, fs, path::PathBuf, process::Command};

fn main() {
    let target = env::var("TARGET").unwrap();
    assert_eq!(target, "x86_64-unknown-linux-gnu");
    assert_eq!(target, env::var("HOST").unwrap(), "native builds only");
    println!("cargo:rerun-if-env-changed=GHOSTTY_VT_PREFIX");
    let prefix = PathBuf::from(env::var_os("GHOSTTY_VT_PREFIX").expect("set GHOSTTY_VT_PREFIX"))
        .canonicalize()
        .unwrap();
    let lib = prefix.join("lib");
    let include = prefix.join("include");
    for path in [
        lib.clone(),
        include.clone(),
        "../../include/ghostty".into(),
        "abi.c".into(),
        "keyboard.c".into(),
        "verify.py".into(),
    ] {
        println!("cargo:rerun-if-changed={}", path.display());
    }
    assert!(Command::new("python3")
        .args(["-B", "verify.py"])
        .arg(&prefix)
        .status()
        .unwrap()
        .success());
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let probe = out.join("abi-probe");
    assert!(
        Command::new("cc")
            .args(["-std=c2x", "-Wall", "-Werror", "abi.c", "-I"])
            .arg(&include)
            .arg("-L")
            .arg(&lib)
            .arg("-lghostty-vt")
            .arg("-o")
            .arg(&probe)
            .status()
            .unwrap()
            .success(),
        "header or link check failed"
    );
    let generated = Command::new(probe)
        .env("LD_LIBRARY_PATH", &lib)
        .output()
        .unwrap();
    assert!(
        generated.status.success(),
        "C allocation failure fixture failed: {:?}",
        generated.status
    );
    fs::write(out.join("constants.rs"), generated.stdout).unwrap();
    let object = out.join("keyboard.o");
    assert!(Command::new("cc")
        .args([
            "-std=c2x",
            "-O2",
            "-Wall",
            "-Werror",
            "-c",
            "keyboard.c",
            "-I"
        ])
        .arg(&include)
        .arg("-o")
        .arg(&object)
        .status()
        .unwrap()
        .success());
    assert!(Command::new("ar")
        .arg("crs")
        .arg(out.join("libalpaca_keyboard.a"))
        .arg(object)
        .status()
        .unwrap()
        .success());
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static=alpaca_keyboard");
    println!("cargo:rustc-link-search=native={}", lib.display());
    println!("cargo:rustc-link-lib=dylib=ghostty-vt");
    println!("cargo:rustc-link-arg=-Wl,-rpath,{}", lib.display());
}
