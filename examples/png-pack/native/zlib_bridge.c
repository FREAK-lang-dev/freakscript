/* Host-only PNG compression/checksum adapter. No VM or game-window calls.
 * zlib validates the full zlib stream (including Adler-32); requiring exact
 * source consumption and output size prevents trailing streams and bombs.
 */
#include <stdint.h>
#include <stdlib.h>
#include <zlib.h>
#include "freak_runtime.h"

/* Duplicate defensive ABI bounds mirror src/png.fk. If the admitted
 * profile changes, update both layers and the refusal suite. One filter byte
 * per row explains the raw limit beyond the indexed pixel budget. */
enum { PNG_INPUT_LIMIT = 16 * 1024 * 1024, PNG_IDAT_LIMIT = 4 * 1024 * 1024,
       PNG_PIXEL_LIMIT = 1024 * 1024, PNG_DIM_LIMIT = 4096,
       PNG_RAW_LIMIT = PNG_PIXEL_LIMIT + PNG_DIM_LIMIT };

int64_t fks_png_crc32(int64_t handle, int64_t offset, int64_t count) {
    int64_t length = 0;
    const unsigned char *src = freak_byte_buffer_view(handle, &length);
    if (!src || length < 0 || length > PNG_INPUT_LIMIT ||
        offset < 0 || count < 0 || offset > length || count > length - offset)
        return -1;
    return (int64_t)crc32(0, src + offset, (uInt)count);
}

int64_t fks_png_inflate(int64_t input, int64_t output, int64_t expected) {
    if (input == output || expected <= 0 || expected > PNG_RAW_LIMIT) return 0;
    int64_t length = 0;
    const unsigned char *src = freak_byte_buffer_view(input, &length);
    if (!src || length <= 0 || length > PNG_IDAT_LIMIT ||
        freak_byte_buffer_status(input) != 0) return 0;
    unsigned char *tmp = malloc((size_t)expected);
    if (!tmp) return 0;
    uLongf dstlen = (uLongf)expected;
    uLong srclen = (uLong)length;
    int rc = uncompress2(tmp, &dstlen, src, &srclen);
    if (rc != Z_OK || dstlen != (uLongf)expected || srclen != (uLong)length) {
        free(tmp);
        return 0;
    }
    freak_byte_buffer_clear_status(output);
    freak_byte_buffer_clear(output);
    freak_byte_buffer_reserve(output, expected);
    if (freak_byte_buffer_status(output) == 0) {
        for (int64_t i = 0; i < expected; ++i) {
            freak_byte_buffer_write_byte(output, tmp[i]);
        }
    }
    free(tmp);
    if (freak_byte_buffer_status(output) != 0 ||
        freak_byte_buffer_length(output) != expected) {
        freak_byte_buffer_clear_status(output);
        freak_byte_buffer_clear(output);
        return 0;
    }
    return 1;
}
