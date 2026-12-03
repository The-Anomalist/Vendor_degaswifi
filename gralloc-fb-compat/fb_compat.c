/*
 * Matched Galcore5 framebuffer ioctl and FD-ownership adapter.
 * Loaded only for the hash-guarded derived gralloc; never interposes libc ioctl.
 * HWC brackets each synchronous post. The opaque native handle is untouched.
 */
#include <errno.h>
#include <pthread.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <unistd.h>

struct post_state {
    int active;
    int fd;
};
static pthread_key_t key;
static pthread_once_t once = PTHREAD_ONCE_INIT;
static int key_error;

static void destroy_state(void *ptr)
{
    struct post_state *s = ptr;
    if (s->fd >= 0)
        close(s->fd);
    free(s);
}
static void make_key(void)
{
    key_error = pthread_key_create(&key, destroy_state);
}
static struct post_state *get_state(void)
{
    if (pthread_once(&once, make_key) || key_error)
        return NULL;
    return pthread_getspecific(key);
}

int degas_fb_post_begin(void)
{
    struct post_state *s;
    if (pthread_once(&once, make_key) || key_error)
        return -ENOMEM;
    s = pthread_getspecific(key);
    if (!s) {
        s = calloc(1, sizeof(*s));
        if (!s)
            return -ENOMEM;
        s->fd = -1;
        if (pthread_setspecific(key, s)) {
            free(s);
            return -ENOMEM;
        }
    }
    if (s->active || s->fd != -1)
        return -EBUSY;
    s->active = 1;
    return 0;
}

int degas_fb_post_end(int post_result, int *fence_fd)
{
    struct post_state *s = get_state();
    if (!s || !s->active || !fence_fd)
        return -EINVAL;
    *fence_fd = -1;
    s->active = 0;
    if (post_result || s->fd < 0) {
        if (s->fd >= 0)
            close(s->fd);
        s->fd = -1;
        return post_result ? post_result : -EPROTO;
    }
    *fence_fd = s->fd;
    s->fd = -1;
    return 0;
}

/* All ioctl call sites in the exact donor pass a third argument. */
int dgctl(int fd, int command, void *arg)
{
    enum { LEGACY_FLIP = 0x6d08, DEGAS_GALCORE5_FLIP = 0x6d40 };
    struct post_state *s;
    int result, *returned_fd;
    if (command != LEGACY_FLIP)
        return ioctl(fd, command, arg);
    s = get_state();
    if (!s || !s->active || s->fd >= 0 || !arg) {
        errno = EPROTO;
        return -1;
    }
    result = ioctl(fd, DEGAS_GALCORE5_FLIP, arg);
    if (result)
        return result;
    /* Exact ARM donor ABI: sizeof=96, fence_fd=88, descriptor=92.
     * The kernel installed this fd in THIS process. Preserve ownership here
     * until HWC finishes post, including a subsequent FLIP_COMMIT failure.
     */
    returned_fd = (int *)((char *)arg + 88);
    s->fd = *returned_fd;
    *returned_fd = -1; /* donor must not keep another alias to an owned fd */
    if (s->fd < 0) {
        errno = EPROTO;
        return -1;
    }
    return 0;
}
