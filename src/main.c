/* Trim the Tree -- an interactive Christmas cartoon for the Atari 8-bit (64K, 800XL/130XE).
 *
 * Scenes: title, the lights (choice), the cat (timing), the ornaments (choice),
 * the star (timing), the finale. Every scene draws on one base picture with patches.
 */
#include <string.h>
#include <peekpoke.h>

#define SCREEN ((unsigned char *)0x8010)
#define TEXT   ((unsigned char *)0x9C00)
#define PMBASE 0xA0
#define P0MEM  ((unsigned char *)0xA400)
#define LINES  176
#define TREE_LINES 146
#define PM_TOP 32           /* player byte for picture line 0 */
#define PM_LEFT 48          /* HPOS for picture pixel x = 0; one pixel = one colour clock */

/* kernel.s */
extern void kernel_init(void);
extern volatile unsigned char frame, light_mode, music_on, sfx;
extern unsigned char pf0[LINES], pf1[LINES], pf2[LINES], line_of_bulb[LINES];

/* assets.s */
extern const unsigned char base_screen[], base_pf0[], base_pf1[], base_pf2[];
extern const unsigned char bulbs[], bulbs_count, orns[], orns_count;
extern const unsigned char *star_patch;
extern const unsigned char star_patch_len, star_top, star_bottom;
extern const unsigned char orn_shade[], orn_row[], sprite_data[];

/* hardware */
#define HPOSP0 0xD000
#define HPOSP1 0xD001
#define HPOSP2 0xD002
#define HPOSP3 0xD003
#define SIZEP0 0xD008
#define SIZEP1 0xD009
#define SIZEP2 0xD00A
#define SIZEP3 0xD00B
#define GRACTL 0xD01D
#define PMBASE_REG 0xD407
#define AUDF2 0xD202
#define PCOLR0 704
#define GPRIOR 623
#define STICK0 632
#define STRIG0 644
#define CONSOL 0xD01F

/* colour tables for the lights, 64 entries each (indexed by line + time) */
const unsigned char warm_tab[64] = {
    0x1E,0x1C,0x1E,0x2C,0x1E,0x1A,0x1E,0x2E,0x1C,0x1E,0x2C,0x1E,0x1E,0x1A,0x2E,0x1E,
    0x1E,0x2C,0x1C,0x1E,0x1E,0x2E,0x1A,0x1E,0x2C,0x1E,0x1E,0x1C,0x2E,0x1E,0x1A,0x1E,
    0x1E,0x1C,0x2E,0x1E,0x1A,0x1E,0x2C,0x1E,0x1E,0x1C,0x1E,0x2E,0x1E,0x1A,0x1E,0x2C,
    0x1C,0x1E,0x1E,0x2E,0x1A,0x1E,0x1E,0x2C,0x1E,0x1C,0x2E,0x1E,0x1E,0x1A,0x1E,0x2E};
const unsigned char blue_tab[64] = {
    0x8E,0x9C,0x8A,0x9E,0x7C,0x8E,0x9A,0x0E,0x8C,0x9E,0x7E,0x8A,0x9C,0x8E,0x0E,0x9A,
    0x8E,0x7C,0x9E,0x8C,0x9A,0x0E,0x8E,0x9C,0x7A,0x8E,0x9E,0x8C,0x0E,0x9A,0x8E,0x7E,
    0x9C,0x8A,0x9E,0x0E,0x8C,0x7E,0x9A,0x8E,0x9C,0x0E,0x8A,0x9E,0x7C,0x8E,0x9A,0x8C,
    0x0E,0x9E,0x8A,0x7C,0x9E,0x8E,0x0E,0x9C,0x8A,0x7E,0x9E,0x8C,0x9A,0x0E,0x8E,0x9C};
const unsigned char rainbow_tab[64] = {
    0x3C,0x3C,0x3C,0x1E,0x1E,0x1E,0xCC,0xCC,0xCC,0x8C,0x8C,0x8C,0x5C,0x5C,0x5C,0x2E,
    0x2E,0x2E,0xBC,0xBC,0xBC,0x6C,0x6C,0x6C,0xEE,0xEE,0xEE,0x9C,0x9C,0x9C,0x4C,0x4C,
    0x4C,0x1E,0x1E,0x1E,0xCC,0xCC,0xCC,0x8C,0x8C,0x8C,0x5C,0x5C,0x5C,0x2E,0x2E,0x2E,
    0xBC,0xBC,0xBC,0x6C,0x6C,0x6C,0xEE,0xEE,0xEE,0x9C,0x9C,0x9C,0x4C,0x4C,0x3C,0x3C};

/* "O Tannenbaum" (traditional), POKEY AUDF at 64 kHz and length in frames; 0,0 ends */
#define G4 80
#define A4 71
#define B4 63
#define C5 60
#define D5 53
#define E5 47
#define F5 45
#define G5 40
#define A5 35
#define Q 24
#define E 12
#define DE 18
#define S 6
const unsigned char song[] = {
    G4,Q,  C5,DE, C5,S, C5,Q+E, D5,E,  E5,DE, E5,S, E5,Q+E, E5,E,
    D5,E,  E5,E,  F5,Q, B4,Q,   D5,Q,  C5,Q,  0,Q,
    G4,Q,  C5,DE, C5,S, C5,Q+E, D5,E,  E5,DE, E5,S, E5,Q+E, E5,E,
    D5,E,  E5,E,  F5,Q, B4,Q,   D5,Q,  C5,Q,  0,Q,
    G5,E,  G5,E,  E5,E, A5,Q+E, G5,E,  G5,E,  F5,E, F5,Q+E,
    F5,E,  F5,E,  D5,E, G5,Q+E, F5,E,  F5,E,  E5,Q, 0,Q,
    G4,Q,  C5,DE, C5,S, C5,Q+E, D5,E,  E5,DE, E5,S, E5,Q+E, E5,E,
    D5,E,  E5,E,  F5,Q, B4,Q,   D5,Q,  C5,Q*2, 0,Q*2,
    0,0};

/* ------------------------------------------------------------------ helpers */

static void wait(unsigned char n) {
    while (n--) {
        unsigned char f = frame;
        while (frame == f) {}
    }
}

#ifdef AUTOPLAY
/* Test build: a script plays the game. The test harness stops at checkpoint() and saves the state. */
unsigned char auto_stick = 15, auto_fire = 0;
unsigned char spr_x[2];
void __fastcall__ checkpoint(unsigned char n) { POKE(0x6F0, n); }
static unsigned char stick(void) { return auto_stick; }
static unsigned char fire(void) { return auto_fire; }
#define SCRIPT_LIGHTS 7     /* > rainbow */
#define SCRIPT_ORNS 13      /* v mixed */
#define CHECK(n) checkpoint(n)
#else
#define CHECK(n)
static unsigned char stick(void) { return PEEK(STICK0) & 15; }
static unsigned char fire(void) { return PEEK(STRIG0) == 0; }
#endif

static void wait_release(void) {
#ifdef AUTOPLAY
    auto_fire = 0;
    return;
#endif
    while (fire() || stick() != 15) {}
}

static void text(unsigned char row, const char *s) {
    unsigned char *p = TEXT + row * 40;
    unsigned char c;
    memset(p, 0, 40);
    while ((c = *s++) != 0) {
        if (c >= 32 && c < 96) c -= 32;
        else if (c < 32) c += 64;
        *p++ = c;
    }
}

static void say(const char *a, const char *b) {
    text(0, a);
    text(1, b);
}

static void beep(unsigned char pitch, unsigned char len) {
    POKE(AUDF2, pitch);
    sfx = len;
}

static void apply(const unsigned char *p, unsigned char n) {
    unsigned int off;
    while (n--) {
        off = p[0] | (p[1] << 8);
        SCREEN[off] = (SCREEN[off] & p[2]) | p[3];
        p += 4;
    }
}

/* patch table entry: .word ptr, .byte len */
static void apply_item(const unsigned char *table, unsigned char i) {
    const unsigned char *e = table + i * 3;
    apply((const unsigned char *)(e[0] | (e[1] << 8)), e[2]);
}

static void reset_picture(void) {
    memcpy(SCREEN, base_screen, 40 * LINES);   /* $8010 + 4080 = $9000: contiguous */
    memcpy(pf0, base_pf0, LINES);
    memcpy(pf1, base_pf1, LINES);
    memcpy(pf2, base_pf2, LINES);
    memset(line_of_bulb, 0, LINES);
    light_mode = 0;
}

/* sprites: frame f of the 16x16 two-player graphic, at picture pixel x, line y */
static unsigned char spr_y[2];

static void sprite_show(unsigned char pair, unsigned char f, unsigned char x, unsigned char y) {
    unsigned char *a = P0MEM + (pair * 0x200);
    unsigned char *b = a + 0x100;
    const unsigned char *src = sprite_data + f * 32;
    unsigned char i, *pa, *pb;
    memset(a + PM_TOP + spr_y[pair], 0, 32);
    memset(b + PM_TOP + spr_y[pair], 0, 32);
    pa = a + PM_TOP + y;
    pb = b + PM_TOP + y;
    for (i = 0; i < 16; ++i) {
        pa[0] = pa[1] = src[i];
        pb[0] = pb[1] = src[i + 16];
        pa += 2;
        pb += 2;
    }
    spr_y[pair] = y;
#ifdef AUTOPLAY
    spr_x[pair] = x;
#endif
    POKE(HPOSP0 + pair * 2, PM_LEFT + x);
    POKE(HPOSP1 + pair * 2, PM_LEFT + x + 16);
}

static void sprite_hide(unsigned char pair) {
#ifdef AUTOPLAY
    spr_x[pair] = 255;
#endif
    POKE(HPOSP0 + pair * 2, 0);
    POKE(HPOSP1 + pair * 2, 0);
}

static void pm_init(void) {
    memset((unsigned char *)0xA300, 0, 0x500);
    POKE(PMBASE_REG, PMBASE);
    POKE(SIZEP0, 1); POKE(SIZEP1, 1); POKE(SIZEP2, 1); POKE(SIZEP3, 1);  /* double width */
    POKE(712, 0);   /* COLOR4 shadow: black border */
    POKE(GRACTL, 3);
    POKE(GPRIOR, 1);
    POKE(PCOLR0, 0x2A); POKE(PCOLR0 + 1, 0x2A);   /* the cat: orange tabby */
    POKE(PCOLR0 + 2, 0x1E); POKE(PCOLR0 + 3, 0x1E); /* the star: gold */
    sprite_hide(0);
    sprite_hide(1);
}

/* ------------------------------------------------------------------ choices */

static unsigned char lights_choice, orn_choice, cat_saved, star_tries;

/* wait for a direction or fire; returns the STICK value (fire = 0) */
static unsigned char choose(void) {
    unsigned char s;
#ifdef AUTOPLAY
    static unsigned char n;
    wait(30);
    return n++ == 0 ? SCRIPT_LIGHTS : SCRIPT_ORNS;
#endif
    wait_release();
    for (;;) {
        s = stick();
        if (s != 15) return s;
        if (fire()) return 0;
    }
}

static void string_lights(void) {
    unsigned char i;
    const unsigned char *e;
    for (i = 0; i < bulbs_count; ++i) {
        e = bulbs + i * 3;
        apply_item(bulbs, i);
        /* mark the bulb's lines so the VBI colours them */
        {
            const unsigned char *p = (const unsigned char *)(e[0] | (e[1] << 8));
            unsigned int off = p[0] | (p[1] << 8);
            unsigned char line = off / 40;
            line_of_bulb[line] = 1;
            if (line + 1 < LINES) line_of_bulb[line + 1] = 1;
        }
        if ((i & 3) == 0) beep(30 + (i & 15), 3);
        wait(1);
    }
}

static const unsigned char orn_hues[4] = {0x40, 0x10, 0x80, 0x50};

static void color_ornaments(void) {
    unsigned char y, s, hue;
    for (y = 0; y < TREE_LINES; ++y) {
        s = orn_shade[y];
        if (s == 0xFF) continue;
        hue = orn_choice < 3 ? orn_hues[orn_choice] : orn_hues[orn_row[y] & 3];
        pf2[y] = hue | (s << 1);
    }
}

static void hang_ornaments(void) {
    unsigned char i;
    color_ornaments();
    for (i = 0; i < orns_count; ++i) {
        if (!cat_saved && (i % 3) == 1) continue;  /* the cat broke these */
        apply_item(orns, i);
        beep(20 + i, 6);
        wait(8);
    }
}

static void place_star(void) {
    unsigned char y;
    for (y = star_top; y < star_bottom; ++y)
        pf2[y] = 0x18 | ((y - star_top) < 4 ? 6 : 4);
    apply(star_patch, star_patch_len);
}

/* ------------------------------------------------------------------ scenes */

static void scene_title(void) {
    reset_picture();
    music_on = 1;
    say("         T R I M   T H E   T R E E", "     A CHRISTMAS CARTOON  * PRESS FIRE");
#ifdef AUTOPLAY
    wait(60); CHECK(1);
#else
    wait_release();
    while (!fire()) {}
#endif
    music_on = 0;
}

static void scene_lights(void) {
    unsigned char s;
    say("IT IS CHRISTMAS EVE. FIRST, THE LIGHTS!", "<WARM WHITE    ^ICY BLUE    >RAINBOW");
    s = choose();
    lights_choice = (s == 11) ? 1 : (s == 14) ? 2 : (s == 7) ? 3 : 1;
    light_mode = lights_choice;
    say("ROUND AND ROUND THE TREE THEY GO...", "");
    string_lights();
    say("BEAUTIFUL.", "");
    wait(60);
    CHECK(2);
}

#define BOX_X 20
static void scene_cat(void) {
    unsigned char x = 128, t, f = 0, pressed = 0, early = 0;
    say("UH OH. MOCHI THE CAT HAS SEEN", "THE BOX OF ORNAMENTS...");
    while (x > BOX_X + 34) {               /* walk in from the right */
        sprite_show(0, f >> 3 & 1, x, 138);
        ++f;
        if ((f & 1) == 0) --x;
        wait(1);
        if (fire()) early = 1;
    }
    say("", "      >>> NOW!  PRESS FIRE! <<<");
    beep(12, 10);
    for (t = 0; t < 40 && !pressed; ++t) {  /* the crouch: the window to save the box */
        sprite_show(0, 2, x + (t & 2 ? 1 : 0), 138);
        wait(1);
#ifdef AUTOPLAY
        if (t == 5) CHECK(3);
        auto_fire = (t == 12);
#endif
        if (fire() && !early) pressed = 1;
        if (!fire()) early = 0;
    }
    if (pressed) {
        cat_saved = 1;
        say("GOT IT! YOU LIFT THE BOX JUST IN TIME.", "MOCHI SULKS UNDER THE TREE.");
        sprite_show(0, 3, x - 6, 124);
        wait(20);
        for (t = 0; t < 30; ++t) { sprite_show(0, 4, 100 + (t >> 2), 138); wait(1); }
    } else {
        cat_saved = 0;
        for (t = 0; t < 12; ++t) { sprite_show(0, 3, x - t * 2, 126 + (t > 6 ? t - 6 : 0)); wait(2); }
        for (t = 0; t < 30; ++t) { beep(t * 3, 4); wait(2); }  /* crash! */
        say("CRASH! A FEW ORNAMENTS DID NOT MAKE IT.", "MOCHI LOOKS VERY PLEASED.");
        sprite_show(0, 4, x - 20, 138);
    }
    wait(60);
    CHECK(4);
    wait(60);
}

static void scene_ornaments(void) {
    unsigned char s;
    say("NOW THE ORNAMENTS. WHICH ONES?", "<RED  ^GOLD  >BLUE  vA BIT OF EVERYTHING");
    s = choose();
    orn_choice = (s == 11) ? 0 : (s == 14) ? 1 : (s == 7) ? 2 : (s == 13) ? 3 : 0;
    say("ONE BY ONE...", "");
    hang_ornaments();
    wait(40);
    CHECK(5);
}

static const signed char wob[32] = {0,3,6,8,10,11,12,12,12,11,10,8,6,3,0,-3,-6,-8,-10,-11,-12,-12,-12,-11,-10,-8,-6,-3,0,0,0,0};

static void scene_star(void) {
    unsigned char t, ok = 0, amp;
    signed char off;
    star_tries = 0;
    while (!ok && star_tries < 3) {
        say("LAST, THE STAR! IT WOBBLES IN YOUR HAND.",
            "PUSH ^ WHEN IT IS RIGHT ABOVE THE TREE!");
        wait_release();
        for (t = 0; ; ++t) {
            amp = (t >> 5) & 3;           /* the wobble grows and shrinks */
            off = wob[t & 31];
            off = amp == 0 ? off / 4 : amp == 1 ? off / 2 : amp == 2 ? off : off / 2;
            sprite_show(1, 6, 72 + off, star_top - 6);
            wait(1);
#ifdef AUTOPLAY
            if (t == 40) CHECK(6);
            auto_stick = (t > 64 && off > -3 && off < 3) ? 14 : 15;
#endif
            if (stick() == 14) break;
            if (t == 255) t = 0;
        }
        if (off > -3 && off < 3) ok = 1;
        else {
            ++star_tries;
            for (t = 0; t < 60; ++t) { sprite_show(1, 6, 72 + off, star_top + t * 2); wait(1); }
            beep(50, 20);
            say(star_tries < 3 ? "OOPS! IT TUMBLES DOWN ONTO MOCHI." : "MOCHI BATS IT BACK UP. FINE, TOGETHER!",
                star_tries < 3 ? "MOCHI WEARS IT PROUDLY. TRY AGAIN." : "");
            wait(120);
        }
    }
    sprite_hide(1);
    place_star();
    beep(8, 30);
    say(ok ? "PERFECT! RIGHT ON TOP." : "THERE. IT IS ON TOP. MOSTLY.", "");
    wait(60);
    CHECK(7);
#ifdef AUTOPLAY
    auto_stick = 15;
#endif
}

static void scene_finale(void) {
    unsigned char y;
    say("THE TREE IS DONE. LAMP OFF...", "");
    wait(60);
    for (y = 0; y < TREE_LINES; ++y) pf0[y] = (pf0[y] & 0xF0) | ((pf0[y] & 0x0F) > 4 ? (pf0[y] & 0x0F) - 2 : pf0[y] & 0x0F);
    sprite_show(0, 5, 100, 140);
    music_on = 1;
    say(cat_saved ? "EVERY ORNAMENT SHINES. MOCHI SNORES." : "A FEW GAPS, BUT PERFECT. MOCHI SNORES.",
        "   MERRY CHRISTMAS!   (FIRE: AGAIN)");
    wait(90);
#ifdef AUTOPLAY
    CHECK(8);
    CHECK(9);
#else
    wait_release();
    while (!fire()) {}
#endif
    music_on = 0;
    sprite_hide(0);
}

int main(void) {
    reset_picture();
    pm_init();
    kernel_init();
    for (;;) {
        cat_saved = 1;
        scene_title();
        scene_lights();
        scene_cat();
        scene_ornaments();
        scene_star();
        scene_finale();
        sprite_hide(0);
        sprite_hide(1);
        reset_picture();
    }
    return 0;
}
