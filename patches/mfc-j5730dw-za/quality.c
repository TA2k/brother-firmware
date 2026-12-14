#include "quality.h"
#include "web_request.h"

static int matches(const unsigned char *bytes, size_t size, const char *text)
{
    size_t i;
    for (i = 0; i < size; ++i) if (!text[i] || bytes[i] != (unsigned char)text[i]) return 0;
    return text[size] == 0;
}

int bh17_parse_quality(const char *method, int authenticated, const char *origin,
                       const char *host, const char *type, const unsigned char *body,
                       size_t length, struct bh17_quality_request *out)
{
    static const char *const fields[] = {
        "cfw_action", "cfw_quality", "cfw_quality_expect", "cfw_quality_revision"
    };
    uint32_t values[4] = {0};
    unsigned seen = 0, field;
    size_t start = 0, end, sep, i;
    if (!out || cfw_validate_form_request(method, authenticated, origin, host, type, body, length)
        != CFW_REQUEST_OK) return 0;
    while (start < length) {
        end = start;
        while (end < length && body[end] != '&') ++end;
        sep = start;
        while (sep < end && body[sep] != '=') ++sep;
        if (sep == start || sep == end || sep + 1 == end) return 0;
        for (field = 0; field < 4; ++field)
            if (matches(body + start, sep - start, fields[field])) break;
        if (field == 4 || (seen & (1u << field))) return 0;
        seen |= 1u << field;
        if (field == 0) {
            if (!matches(body + sep + 1, end - sep - 1, "set_quality")) return 0;
        } else {
            for (i = sep + 1; i < end; ++i) {
                if (i - sep > 10 || body[i] < '0' || body[i] > '9' ||
                    values[field] > (UINT32_MAX - (body[i] - '0')) / 10u) return 0;
                values[field] = values[field] * 10u + body[i] - '0';
            }
        }
        if (end == length) break;
        start = end + 1;
        if (start == length) return 0;
    }
    if (seen != 15 || values[1] > 1 || values[2] > 1) return 0;
    out->mode = values[1];
    out->expected.packed = values[2]; out->expected.revision = values[3];
    return 1;
}

static int force_high(void)
{
    struct bh17_rules quality = bh17_quality_get();
    return !bh17_rules_blocked() && quality.packed == 1;
}

int bh17_print_quality(uint32_t context, unsigned requested)
{
    typedef int (*write_fn)(uint32_t, const char *, unsigned);
    const char *value;
    char line[40];
    unsigned size = 0;
    if (force_high()) requested = 5;
    value = requested == 3 ? "@PJL SET PRINTQUALITY=DRAFT\n" :
           requested == 5 ? "@PJL SET PRINTQUALITY=HIGH\n" : "@PJL SET PRINTQUALITY=NORMAL\n";
    while (value[size]) { line[size] = value[size]; ++size; }
    line[size] = 0;
    return ((write_fn)(uintptr_t)0x408147e9)(context, line, size);
}

unsigned bh17_pjl_enter_language(uint32_t context, uint32_t command)
{
    typedef unsigned (*set_fn)(unsigned, unsigned, const uint32_t *, unsigned);
    typedef unsigned (*language_fn)(uint32_t, uint32_t);
    const uint32_t high = 2;
    unsigned language = ((language_fn)(uintptr_t)0x4076c06f)(context, command);
    if (language >= 6 && language <= 26 && force_high())
        ((set_fn)(uintptr_t)0x4076f921)(0x34c, 0x714, &high, sizeof high);
    return language;
}

unsigned bh17_raw_quality(uint32_t descriptor, unsigned type, const uint8_t *requested, unsigned update)
{
    typedef unsigned (*set_fn)(uint32_t, unsigned, const uint8_t *, unsigned);
    uint8_t quality = *requested;
    if (quality <= 2 && force_high()) quality = 2;
    return ((set_fn)(uintptr_t)0x4093f705)(descriptor, type, &quality, update);
}
