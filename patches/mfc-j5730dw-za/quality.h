#ifndef BH17_QUALITY_H
#define BH17_QUALITY_H

#include "policies.h"

#ifndef BH17_QUALITY_STATE
#error Build must supply the quality cache address
#endif
struct bh17_quality_request {
    uint32_t mode;
    struct bh17_rules expected;
};
struct bh17_rules bh17_quality_get(void);
unsigned bh17_quality_status(void);
enum bh17_rules_result bh17_quality_save(const struct bh17_quality_request *);
int bh17_parse_quality(const char *, int, const char *, const char *, const char *,
                       const unsigned char *, size_t, struct bh17_quality_request *);
int bh17_print_quality(uint32_t, unsigned);
unsigned bh17_pjl_enter_language(uint32_t, uint32_t);
unsigned bh17_raw_quality(uint32_t, unsigned, const uint8_t *, unsigned);

#endif
