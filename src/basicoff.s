; Runs while the game file loads (INITAD): switch BASIC off on XL/XE machines, so the game gets
; the RAM at $A000-$BFFF even if the player did not hold OPTION. Then reopen the screen editor,
; so the OS moves its screen to the top of memory and sets MEMTOP again.
PORTB   = $D301
BASICF  = $03F8
RAMTOP  = $6A
ICCOM   = $0342
ICBAL   = $0344
ICBAH   = $0345
ICAX1   = $034A
ICAX2   = $034B
CIOV    = $E456

        lda PORTB
        ora #$02
        sta PORTB
        lda #$01
        sta BASICF
        lda #$C0
        sta RAMTOP
        ldx #$00
        lda #$0C                ; CLOSE #0
        sta ICCOM,x
        jsr CIOV
        ldx #$00
        lda #$03                ; OPEN #0,12,0,"E:"
        sta ICCOM,x
        lda #<ename
        sta ICBAL,x
        lda #>ename
        sta ICBAH,x
        lda #$0C
        sta ICAX1,x
        lda #$00
        sta ICAX2,x
        jsr CIOV
        rts
ename:  .byte "E:", $9B
