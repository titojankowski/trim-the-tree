; Display kernel and vertical-blank work for Trim the Tree.
;
; Display list: 24 blank lines, 176 lines of ANTIC mode E (160 x 176, 4 colours),
; 2 lines of mode 2 text. One DLI fires on the last blank line; it then sets
; COLPF0/1/2 for every one of the 176 picture lines from _pf0/_pf1/_pf2.

        .export _kernel_init, _frame, _light_mode, _light_count, _music_on, _sfx
        .export _pf0, _pf1, _pf2, _line_of_bulb
        .import _rainbow_tab, _warm_tab, _blue_tab, _song

SCREEN  = $8010         ; line 102 starts at $9000: a new LMS there (4K boundary)
TEXT    = $9C00         ; 2 x 40 characters
DLIST   = $9D00
LINES   = 176

WSYNC   = $D40A
COLPF0  = $D016
COLPF1  = $D017
COLPF2  = $D018
COLBK   = $D01A
NMIEN   = $D40E
AUDF1   = $D200
AUDC1   = $D201
AUDF2   = $D202
AUDC2   = $D203
AUDCTL  = $D208
SKCTL   = $D20F
VDSLST  = $0200
SDLSTL  = $0230
SDMCTL  = $022F
ATRACT  = $004D
SETVBV  = $E45C
XITVBV  = $E462

        .segment "BSS"
_pf0:           .res LINES
_pf1:           .res LINES
_pf2:           .res LINES
_line_of_bulb:  .res LINES      ; 1 = this line has a lit bulb (lights twinkle only there)
_frame:         .res 1
_light_mode:    .res 1          ; 0 off, 1 warm, 2 blue, 3 rainbow
_light_count:   .res 1          ; unused by the kernel; kept for C
_music_on:      .res 1
_sfx:           .res 1          ; frames left of the sound effect on channel 2
note_left:      .res 1

        .segment "ZEROPAGE"
note_ptr:       .res 2          ; (zp),y needs zero page

        .segment "CODE"

; void kernel_init(void): build the display list, install the DLI and the VBI.
_kernel_init:
        ; display list
        ldx #0
        lda #$70                ; 8 blank lines
        sta DLIST,x
        inx
        sta DLIST,x
        inx
        lda #$F0                ; 8 blank lines + DLI
        sta DLIST,x
        inx
        lda #$4E                ; mode E + LMS
        sta DLIST,x
        inx
        lda #<SCREEN
        sta DLIST,x
        inx
        lda #>SCREEN
        sta DLIST,x
        inx
        ldy #101                ; lines 1..101
        lda #$0E
@a:     sta DLIST,x
        inx
        dey
        bne @a
        lda #$4E                ; line 102: LMS $9000
        sta DLIST,x
        inx
        lda #$00
        sta DLIST,x
        inx
        lda #$90
        sta DLIST,x
        inx
        ldy #LINES-103          ; lines 103..175
        lda #$0E
@b:     sta DLIST,x
        inx
        dey
        bne @b
        lda #$42                ; text line + LMS
        sta DLIST,x
        inx
        lda #<TEXT
        sta DLIST,x
        inx
        lda #>TEXT
        sta DLIST,x
        inx
        lda #$02
        sta DLIST,x
        inx
        lda #$41                ; jump and wait for vertical blank
        sta DLIST,x
        inx
        lda #<DLIST
        sta DLIST,x
        inx
        lda #>DLIST
        sta DLIST,x

        lda #0
        sta NMIEN
        lda #<dli
        sta VDSLST
        lda #>dli
        sta VDSLST+1
        lda #<DLIST
        sta SDLSTL
        lda #>DLIST
        sta SDLSTL+1
        lda #$3E                ; normal width, missiles+players, single-line, DL DMA
        sta SDMCTL
        lda #$C0                ; DLI + VBI
        sta NMIEN
        ; POKEY: plain 64 kHz, sound on
        lda #0
        sta AUDCTL
        lda #3
        sta SKCTL
        ; deferred VBI
        ldy #<vbi
        ldx #>vbi
        lda #7
        jmp SETVBV

; The picture kernel: runs from the last blank line to the end of the picture.
dli:    pha
        txa
        pha
        tya
        pha
        ldy #0
@line:  lda _pf0,y
        ldx _pf1,y
        sta WSYNC
        sta COLPF0
        stx COLPF1
        lda _pf2,y
        sta COLPF2
        iny
        cpy #LINES
        bne @line
        ; text lines: dark background, bright letters
        lda #$0E
        ldx #$00
        sta WSYNC
        stx COLPF2
        sta COLPF1
        pla
        tay
        pla
        tax
        pla
        rti

; Deferred VBI: frame counter, twinkling lights, music, sound effect.
vbi:    inc _frame
        lda #0
        sta ATRACT
        sta COLBK
        ; lights: one colour per line, only on lines with a bulb
        lda _light_mode
        beq @nolights
        cmp #1
        bne @n1
        lda #<_warm_tab
        ldx #>_warm_tab
        bne @go
@n1:    cmp #2
        bne @n2
        lda #<_blue_tab
        ldx #>_blue_tab
        bne @go
@n2:    lda #<_rainbow_tab
        ldx #>_rainbow_tab
@go:    sta @tab+1
        stx @tab+2
        lda _frame
        lsr a
        lsr a
        sta phase
        ldy #0
@l:     lda _line_of_bulb,y
        beq @skip
        tya
        clc
        adc phase
        and #63
        tax
@tab:   lda $FFFF,x             ; self-modified: the chosen 64-entry colour table
        sta _pf1,y
@skip:  iny
        cpy #146
        bne @l
@nolights:
        ; music on channel 1 (song: pairs of AUDF, frames; AUDF 0 = rest; frames 0 = loop)
        lda _music_on
        beq @mute
        lda note_ptr+1
        bne @playing
        lda #<_song
        sta note_ptr
        lda #>_song
        sta note_ptr+1
        lda #1
        sta note_left
@playing:
        dec note_left
        bne @hold
        ldy #1
        lda (note_ptr),y
        bne @next
        lda #<_song             ; end: loop
        sta note_ptr
        lda #>_song
        sta note_ptr+1
        ldy #1
        lda (note_ptr),y
@next:  sta note_left
        ldy #0
        lda (note_ptr),y
        sta AUDF1
        beq @rest
        lda #$A6                ; pure tone, volume 6
        bne @setc
@rest:  lda #$A0
@setc:  sta AUDC1
        clc
        lda note_ptr
        adc #2
        sta note_ptr
        bcc @hold
        inc note_ptr+1
@hold:  ; short release at the end of each note
        lda note_left
        cmp #2
        bne @sfx
        lda #$A2
        sta AUDC1
        jmp @sfx
@mute:  lda #$A0
        sta AUDC1
        lda #0
        sta note_ptr+1
@sfx:   lda _sfx
        beq @sfxoff
        dec _sfx
        lsr a
        ora #$A0
        sta AUDC2
        jmp XITVBV
@sfxoff:
        lda #$A0
        sta AUDC2
        jmp XITVBV

        .segment "BSS"
phase:  .res 1
