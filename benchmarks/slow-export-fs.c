/* Private FUSE fixture for the GTK export destination. */
#define _POSIX_C_SOURCE 200809L
#define _FILE_OFFSET_BITS 64
#define FUSE_USE_VERSION 31

#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <fuse3/fuse.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

static int backing;
static long delay_ms;
static int write_error;

static const char *relative(const char *path) {
    return path[1] ? path + 1 : ".";
}

static int metadata(const char *path, struct stat *st, struct fuse_file_info *fi) {
    (void)fi;
    return fstatat(backing, relative(path), st, AT_SYMLINK_NOFOLLOW) ? -errno : 0;
}

static int list(const char *path, void *buf, fuse_fill_dir_t fill, off_t off,
                struct fuse_file_info *fi, enum fuse_readdir_flags flags) {
    (void)off;
    (void)fi;
    (void)flags;
    int fd = openat(backing, relative(path), O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
    if (fd < 0) return -errno;
    DIR *dir = fdopendir(fd);
    if (!dir) {
        int error = errno;
        close(fd);
        return -error;
    }
    errno = 0;
    struct dirent *entry;
    while ((entry = readdir(dir)) != NULL) {
        if (fill(buf, entry->d_name, NULL, 0, 0)) break;
    }
    int error = errno;
    closedir(dir);
    return -error;
}

static int make_dir(const char *path, mode_t mode) {
    return mkdirat(backing, relative(path), mode) ? -errno : 0;
}

static int remove_dir(const char *path) {
    return unlinkat(backing, relative(path), AT_REMOVEDIR) ? -errno : 0;
}

static int remove_file(const char *path) {
    return unlinkat(backing, relative(path), 0) ? -errno : 0;
}

static int make_file(const char *path, mode_t mode, struct fuse_file_info *fi) {
    int fd = openat(backing, relative(path), fi->flags | O_NOFOLLOW, mode);
    if (fd < 0) return -errno;
    fi->fh = (unsigned long)fd;
    fi->direct_io = 1;
    return 0;
}

static int open_file(const char *path, struct fuse_file_info *fi) {
    return make_file(path, 0, fi);
}

static int release(const char *path, struct fuse_file_info *fi) {
    (void)path;
    return close((int)fi->fh) ? -errno : 0;
}

static int truncate_file(const char *path, off_t len, struct fuse_file_info *fi) {
    if (fi) return ftruncate((int)fi->fh, len) ? -errno : 0;
    int fd = openat(backing, relative(path), O_WRONLY | O_NOFOLLOW);
    if (fd < 0) return -errno;
    int status = ftruncate(fd, len) ? -errno : 0;
    close(fd);
    return status;
}

static int read_file(const char *path, char *buf, size_t len, off_t off,
                     struct fuse_file_info *fi) {
    (void)path;
    ssize_t count = pread((int)fi->fh, buf, len, off);
    return count < 0 ? -errno : (int)count;
}

static int write_file(const char *path, const char *buf, size_t len, off_t off,
                      struct fuse_file_info *fi) {
    (void)path;
    struct timespec delay = {.tv_sec = delay_ms / 1000,
                             .tv_nsec = delay_ms % 1000 * 1000000L};
    while (nanosleep(&delay, &delay) && errno == EINTR) {
        if (fuse_interrupted()) return -EINTR;
    }
    if (write_error && off >= 65536) {
        fprintf(stderr, "injected errno=%d offset=%lld\n", write_error, (long long)off);
        return -write_error;
    }
    ssize_t count = pwrite((int)fi->fh, buf, len, off);
    return count < 0 ? -errno : (int)count;
}

int main(int argc, char **argv) {
    if (argc != 5) {
        fprintf(stderr, "usage: %s EMPTY_BACKING EMPTY_MOUNTPOINT DELAY_MS ok|io|cancel\n", argv[0]);
        return 2;
    }
    char *end;
    delay_ms = strtol(argv[3], &end, 10);
    if (!argv[3][0] || *end || delay_ms < 0 || delay_ms > 20) return 2;
    if (!strcmp(argv[4], "io")) write_error = EIO;
    else if (!strcmp(argv[4], "cancel")) write_error = ECANCELED;
    else if (strcmp(argv[4], "ok")) return 2;

    backing = open(argv[1], O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
    if (backing < 0) {
        perror("open backing");
        return 1;
    }
    static const struct fuse_operations ops = {
        .getattr = metadata, .readdir = list,
        .mkdir = make_dir, .rmdir = remove_dir, .unlink = remove_file,
        .create = make_file, .open = open_file, .release = release,
        .truncate = truncate_file, .read = read_file, .write = write_file,
    };
    char *fuse_args[] = {argv[0], "-f", "-o", "default_permissions", argv[2], NULL};
    int status = fuse_main(5, fuse_args, &ops, NULL);
    close(backing);
    return status;
}
