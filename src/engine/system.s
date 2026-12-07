; ===========================================================================
; Video setup, palettes, pacing, audio, utilities
; ===========================================================================

; Our descriptors: step 1 on write. Selects IDX_T in A and IDX_C in B.
setup_indexes:
  jsr cl_wait
  ldx #IDX_P
@each:
  stx IDXA_SELECT
  lda #CFG_IDXA_FLAGS
  sta CFG_SELECT
  lda #(1 << IDX_FLAG_W_STP_ENA)
  sta CFG_PORT
  lda #CFG_IDXA_STP_L
  sta CFG_SELECT
  lda #1
  sta CFG_PORT
  lda #CFG_IDXA_STP_H
  sta CFG_SELECT
  stz CFG_PORT
  lda #CFG_IDXA_ADDR_H
  sta CFG_SELECT
  stz CFG_PORT
  dex
  bpl @each
select_ours:
  lda #IDX_T
  sta IDXA_SELECT
  lda #IDX_C
  sta IDXB_SELECT
  rts

; title and panels: UI bank as the main background bank, no scroll
screen_view:
  SetChrBanks #3, #4, #3, #3, #2
  SetScroll #0, #0
  rts

; play: terrain main, UI alternate, field scrolled 4 px
play_view:
  SetChrBanks #4, #3, #3, #3, #2
  SetScroll #0, #4
  jmp setup_indexes

; region (A = 0-4) terrain into CHR bank 4, unless it is there
use_region:
  cmp cur_region
  beq @rts
  sta cur_region
  cmp #0
  bne :+
  UseTileset CHR_TERRAIN1, #4
  jmp @done
: cmp #1
  bne :+
  UseTileset CHR_TERRAIN2, #4
  jmp @done
: cmp #2
  bne :+
  UseTileset CHR_TERRAIN3, #4
  jmp @done
: cmp #3
  bne :+
  UseTileset CHR_TERRAIN4, #4
  jmp @done
: UseTileset CHR_TERRAIN5, #4
@done:
  jsr cl_wait
@rts:
  rts

; A = palette RAM low byte (bank * 16 + colour * 2): window A's IDX_P there
pal_seek:
  pha
  lda #IDX_P
  sta IDXA_SELECT
  lda #CFG_IDXA_ADDR_H
  sta CFG_SELECT
  stz CFG_PORT
  lda #CFG_IDXA_ADDR_M
  sta CFG_SELECT
  lda #>PAL_RAM
  sta CFG_PORT
  lda #CFG_IDXA_ADDR_L
  sta CFG_SELECT
  pla
  sta CFG_PORT
  rts

; banks 4-9 from theme_pal for `region`
region_palettes:
  jsr setup_indexes
  lda #(4 * 16)
  jsr pal_seek
  lda #<theme_pal
  sta ptr
  lda #>theme_pal
  sta ptr+1
  ldx region
  beq @copy
: clc
  lda ptr
  adc #96
  sta ptr
  lda ptr+1
  adc #0
  sta ptr+1
  dex
  bne :-
@copy:
  ldy #0
: lda (ptr),y
  sta IDXA_PORT
  iny
  cpy #96
  bne :-
  stz water_ph
  jmp select_ours

; every 12 frames the water turns
cycle_water:
  lda frames
  and #15
  bne @rts
  lda water_ph
  inc a
  and #3
  sta water_ph
  ; ptr = water_cycle + region * 64 + phase * 16
  lda region
  asl a
  asl a
  ora water_ph
  asl a
  asl a
  asl a
  asl a                               ; low byte of (region*4+phase)*16
  sta tmp
  lda region
  lsr a
  lsr a                               ; high part: region*64 >= 256 from region 4
  sta tmp+1
  clc
  lda #<water_cycle
  adc tmp
  sta ptr
  lda #>water_cycle
  adc tmp+1
  sta ptr+1
  lda #(PAL_WATER * 16)
  jsr pal_seek
  ldy #0
: lda (ptr),y
  sta IDXA_PORT
  iny
  cpy #16
  bne :-
  jmp select_ours
@rts:
  rts

; ---------------------------------------------------------------------------
; Frame pacing and input
; ---------------------------------------------------------------------------
frame_wait:
  WaitTick
fw_after:
  sta ticks
  inc frames
  TickSound #VOICE_SFX
  ReadPad #0
  sta pad
  lda pad_prev
  eor #$FF
  and pad
  sta pad_new
  lda pad
  sta pad_prev
  jmp select_ours

; ---------------------------------------------------------------------------
; Sound effects (voice 3) with priorities
; ---------------------------------------------------------------------------
sfx_prio_tbl: .byte 1, 2, 2, 3, 5, 4, 4, 5, 6, 6, 1
sfx_len_tbl:  .byte 8, 10, 10, 24, 70, 30, 30, 50, 20, 15, 3

; A = SFX_ID_*
sfx:
  tax
  lda sfx_t
  beq @play
  lda sfx_prio_tbl,x
  cmp sfx_prio
  bcs @play
  rts
@play:
  lda sfx_prio_tbl,x
  sta sfx_prio
  lda sfx_len_tbl,x
  sta sfx_t
  txa
  asl a
  tax
  jmp (sfx_jump,x)
sfx_jump:
  .addr @fire, @brick, @steel, @boom, @bigboom, @appear, @pickup, @life, @pause, @select, @tick
@fire:
  PlaySound SFX_FIRE, #VOICE_SFX
  jmp select_ours
@brick:
  PlaySound SFX_BRICK, #VOICE_SFX
  jmp select_ours
@steel:
  PlaySound SFX_STEEL, #VOICE_SFX
  jmp select_ours
@boom:
  PlaySound SFX_BOOM, #VOICE_SFX
  jmp select_ours
@bigboom:
  PlaySound SFX_BIGBOOM, #VOICE_SFX
  jmp select_ours
@appear:
  PlaySound SFX_APPEAR, #VOICE_SFX
  jmp select_ours
@pickup:
  PlaySound SFX_PICKUP, #VOICE_SFX
  jmp select_ours
@life:
  PlaySound SFX_LIFE, #VOICE_SFX
  jmp select_ours
@pause:
  PlaySound SFX_PAUSE, #VOICE_SFX
  jmp select_ours
@select:
  PlaySound SFX_SELECT, #VOICE_SFX
  jmp select_ours
@tick:
  PlaySound SFX_TICK, #VOICE_SFX
  jmp select_ours

; ---------------------------------------------------------------------------
; Music
; ---------------------------------------------------------------------------

; A = MUS_*: plays it unless it is playing
play_music:
  cmp music
  bne play_music_force
  rts
play_music_force:
  pha
  jsr stop_music
  pla
  sta music
  asl a
  tax
  jmp (play_jump,x)
play_jump:
  .addr @none, @title, @start, @b1, @b2, @b3, @b4, @b5, @tally, @over, @ending
@title:
  PlaySong SONG_TITLE
  jmp setup_indexes
@start:
  PlaySong SONG_START
  jmp setup_indexes
@b1:
  PlaySong SONG_BATTLE1
  jmp setup_indexes
@b2:
  PlaySong SONG_BATTLE2
  jmp setup_indexes
@b3:
  PlaySong SONG_BATTLE3
  jmp setup_indexes
@b4:
  PlaySong SONG_BATTLE4
  jmp setup_indexes
@b5:
  PlaySong SONG_BATTLE5
  jmp setup_indexes
@tally:
  PlaySong SONG_TALLY
  jmp setup_indexes
@over:
  PlaySong SONG_GAMEOVER
  jmp setup_indexes
@ending:
  PlaySong SONG_ENDING
@none:
  jmp setup_indexes

stop_music:
  StopSound #VOICE_SFX
  stz sfx_t
  lda music
  stz music
  asl a
  tax
  jmp (stop_jump,x)
stop_jump:
  .addr @none, @title, @start, @b1, @b2, @b3, @b4, @b5, @tally, @over, @ending
@title:
  StopSong SONG_TITLE
  jmp setup_indexes
@start:
  StopSong SONG_START
  jmp setup_indexes
@b1:
  StopSong SONG_BATTLE1
  jmp setup_indexes
@b2:
  StopSong SONG_BATTLE2
  jmp setup_indexes
@b3:
  StopSong SONG_BATTLE3
  jmp setup_indexes
@b4:
  StopSong SONG_BATTLE4
  jmp setup_indexes
@b5:
  StopSong SONG_BATTLE5
  jmp setup_indexes
@tally:
  StopSong SONG_TALLY
  jmp setup_indexes
@over:
  StopSong SONG_GAMEOVER
  jmp setup_indexes
@ending:
  StopSong SONG_ENDING
@none:
  jmp setup_indexes

; ---------------------------------------------------------------------------
; Utilities
; ---------------------------------------------------------------------------

; 16-bit xorshift: A = next random byte. Keeps X and Y.
rand:
  lda seed+1
  lsr a
  lda seed
  ror a
  eor seed+1
  sta seed+1
  ror a
  eor seed
  sta seed
  eor seed+1
  sta seed+1
  lda seed
  eor frames
  rts

clear_bss:
  lda #<__BSS_RUN__
  sta ptr
  lda #>__BSS_RUN__
  sta ptr+1
  ldx #>__BSS_SIZE__
  ldy #0
  lda #0
@pages:
  cpx #0
  beq @tail
: sta (ptr),y
  iny
  bne :-
  inc ptr+1
  dex
  bra @pages
@tail:
  cpy #<__BSS_SIZE__
  beq @done
  sta (ptr),y
  iny
  bra @tail
@done:
  rts
