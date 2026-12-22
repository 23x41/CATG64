; a guest that tries out its network card: asks the network for 10.0.2.2, then talks
; to a second one like itself.  Says on the serial port what worked.
; With GETTER it has small buffers and little time, and with GIVER it sends a GETTER
; a frame too long for those, a very short one, and then many at once
RX      equ 0x100000                    ; 8 descriptors to receive
TX      equ 0x101000                    ; 8 to send
FRAME   equ 0x102000                    ; what we send
BUFS    equ 0x110000
        bits 16
        org 0x7c00
        jmp 0:start
start:  cli
        xor ax, ax
        mov ds, ax
        mov es, ax
        mov ss, ax
        mov sp, 0x7000
        sti
        mov ax, 0x0205                  ; the rest of this program: 5 sectors
        mov bx, 0x7e00
        mov cx, 2
        mov dx, 0x80
        int 0x13
        jc $
        cli
        lgdt [gdtr]
        mov eax, cr0
        or al, 1
        mov cr0, eax
        jmp 8:main
        align 8
gdt:    dq 0, 0x00cf9a000000ffff, 0x00cf92000000ffff
gdtr:   dw 23
        dd gdt
        times 510 - ($ - $$) db 0
        dw 0xaa55

        bits 32
print:  mov dx, 0x3f8                   ; esi: text
.next:  lodsb
        test al, al
        jz .done
        out dx, al
        jmp .next
.done:  ret
config: mov dx, 0xcf8                   ; eax: address -> eax
        out dx, eax
        mov dx, 0xcfc
        in eax, dx
        ret
; sends the frame at FRAME, [size] bytes, and waits until the card has it
send:   mov edi, [next]
        mov eax, edi
        shl eax, 4
        add eax, TX
        mov dword [eax], FRAME
        mov dword [eax + 4], 0
        mov dword [eax + 12], 0
        mov edx, [size]
        or edx, 0x0b000000
        mov [eax + 8], edx
        inc edi
        and edi, 7
        mov [next], edi
        mov [ebp + 0x3818], edi
.wait:  test byte [eax + 12], 1
        jz .wait
        ret
; waits a while for a frame -> ZF if none came, else esi: the frame
receive: rdtsc
        mov ecx, edx
        mov ebx, eax
.look:  mov edi, [place]
        shl edi, 4
        cmp dword [edi + RX + 12], 0
        jne .got
        rdtsc
        sub eax, ebx
        sbb edx, ecx
        cmp eax, 200000000
        jb .look
        xor eax, eax
        ret
.got:   mov esi, [edi + RX]
        mov dword [edi + RX + 12], 0
        mov eax, [place]
        mov [ebp + 0x2818], eax
        inc eax
        and eax, 7
        mov [place], eax
        or eax, 1
        ret
; the first 12 bytes of FRAME: to edi (0: everybody), from us
head:   mov eax, [ebp + 0x5400]
        mov [FRAME + 6], eax
        mov ax, [ebp + 0x5404]
        mov [FRAME + 10], ax
        mov dword [FRAME], -1
        mov word [FRAME + 4], -1
        test edi, edi
        jz .all
        mov eax, [edi]
        mov [FRAME], eax
        mov ax, [edi + 4]
        mov [FRAME + 4], ax
.all:   ret

main:   mov ax, 16
        mov ds, ax
        mov es, ax
        mov ss, ax
        mov esp, 0x7000
        mov edi, RX
        mov ecx, 0x8000
        xor eax, eax
        rep stosd
        mov eax, 0x80001800
        call config
        cmp eax, 0x100e8086
        jne $
        mov eax, 0x80001810
        call config
        and eax, -16
        mov ebp, eax
        mov esi, t_card
        call print
        xor ecx, ecx                    ; the rings
.ring:  mov eax, ecx
        shl eax, 11
        add eax, BUFS
        mov edx, ecx
        shl edx, 4
        mov [edx + RX], eax
        inc ecx
        cmp ecx, 8
        jne .ring
        mov dword [ebp + 0x2800], RX
        mov dword [ebp + 0x2808], 128
        mov dword [ebp + 0x2818], 7
        mov dword [ebp + 0x100], 0x04008002
        ; nonsense must not reach the host: a ring and frames outside our memory
        mov dword [ebp + 0x400], 0x0040010a
        mov dword [ebp + 0x3800], 0xfffffff0
        mov dword [ebp + 0x3804], 0xffffffff
        mov dword [ebp + 0x3808], 0xfffffff0
        mov dword [ebp + 0x3818], 5
        call pause_
        mov dword [ebp + 0x3800], 0x03fffff8    ; half of the first descriptor is behind the end
        mov dword [ebp + 0x3804], 0
        call pause_
        mov dword [TX], 0x03fffff0              ; as is most of this frame
        mov dword [TX + 8], 0x0b000400
        mov dword [TX + 16], 0x18010000         ; and all of this one
        mov dword [TX + 24], 0x0b000040
        mov dword [ebp + 0x3818], 0
        mov dword [ebp + 0x3810], 0
        mov dword [ebp + 0x3800], TX
        mov dword [ebp + 0x3808], 128
        mov dword [ebp + 0x3818], 2
        call pause_
        cmp dword [ebp + 0x3810], 2
        jne $
        mov dword [next], 2
        mov esi, t_bad
        call print
%ifdef GETTER
        mov edi, BUFS
        mov ecx, 0x4000
        mov al, 0xee
        rep stosb
        mov dword [ebp + 0x100], 0x00038002     ; buffers of 256 bytes, and the checksum too
.ready: xor edi, edi                    ; to everybody: 88B8, "I am ready"
        call head
        mov word [FRAME + 12], 0xb888
        call send
        call receive
        jz .ready
        jmp .first
.more:  call receive
        jz .more
.first: cmp word [esi + 12], 0xb988     ; the long one
        je .bad
        cmp word [esi + 12], 0xba88     ; the short one
        jne .more
        cmp word [edi + RX + 8], 64     ; 60, and 4 for the checksum
        jne .bad
        mov ecx, 44
.zero:  cmp byte [esi + ecx + 19], 0
        jne .bad
        loop .zero
        mov esi, t_short
        call print
        mov edi, BUFS                   ; is anything behind the 256 bytes?
.behind: test edi, 0x700
        jz .fine
        cmp byte [edi], 0xee
        jne .bad
.fine:  inc edi
        cmp edi, BUFS + 0x4000
        jne .behind
        mov esi, t_small
        call print
        call pause_                     ; all the others come while nobody looks
        mov dword [count], 0
.count: call receive
        jz .bad
        cmp word [esi + 12], 0xbb88
        jne .count
        mov eax, [count]
        cmp [esi + 14], eax
        jne .bad
        inc eax
        mov [count], eax
        cmp eax, 200
        jne .count
        mov esi, t_queue
        call print
        jmp $
.bad:   mov esi, t_wrong
        call print
        jmp $
count:  dd 0
%endif
%ifdef GIVER
.ready: call receive
        jz .ready
        cmp word [esi + 12], 0xb888
        jne .ready
        lea edi, [esi + 6]
        call head
        mov edi, FRAME + 14
        mov ecx, 1000
        mov al, 0x55
        rep stosb
        mov word [FRAME + 12], 0xb988
        mov dword [size], 1000
        call send
        mov word [FRAME + 12], 0xba88
        mov dword [size], 20
        call send
        mov word [FRAME + 12], 0xbb88
        mov dword [size], 64
        mov dword [FRAME + 14], 0
.many:  call send
        inc dword [FRAME + 14]
        cmp dword [FRAME + 14], 200
        jne .many
        mov esi, t_sent
        call print
        jmp $
%endif
        ; who has 10.0.2.2?
.ask:   xor edi, edi
        call head
        mov esi, arp
        mov edi, FRAME + 12
        mov ecx, 10
        rep movsb
        mov esi, FRAME + 6
        mov ecx, 6
        rep movsb
        mov dword [edi], 0x3202000a     ; 10.0.2.50
        mov dword [edi + 4], 0
        mov word [edi + 8], 0
        mov dword [edi + 10], 0x0202000a
        call send
.arp:   call receive
        jz .ask
        cmp dword [esi + 12], 0x01000608
        jne .arp
        cmp word [esi + 20], 0x0200
        jne .arp
        cmp dword [esi + 28], 0x0202000a
        jne .arp
        mov esi, t_arp
        call print
        ; to everybody: 88B5.  Who hears that answers with 88B6, to the sender only
.talk:  xor edi, edi
        call head
        mov word [FRAME + 12], 0xb588
        call send
.hear:  call receive
        jz .talk
        cmp word [esi + 12], 0xb588
        je .other
        cmp word [esi + 12], 0xb688
        jne .hear
        mov eax, [esi]                  ; is it really for us?
        cmp eax, [ebp + 0x5400]
        jne .wrong
        mov esi, t_mine
        jmp .say
.wrong: mov esi, t_wrong
.say:   call print
        jmp .hear
.other: mov eax, [esi + 6]              ; our own words must not come back
        cmp eax, [ebp + 0x5400]
        je .wrong
        lea edi, [esi + 6]
        call head
        mov word [FRAME + 12], 0xb688
        call send
        jmp .hear

pause_: rdtsc
        mov ebx, eax
.l:     rdtsc
        sub eax, ebx
        cmp eax, 50000000
        jb .l
        ret
arp:    db 8, 6, 0, 1, 8, 0, 6, 4, 0, 1
next:   dd 0
size:   dd 64
place:  dd 0
t_card: db "ok card", 10, 0
t_bad:  db "ok nonsense", 10, 0
t_arp:  db "ok network", 10, 0
t_mine: db "ok neighbour", 10, 0
t_sent: db "ok sent", 10, 0
t_small: db "ok small buffers", 10, 0
t_short: db "ok short frame", 10, 0
t_queue: db "ok queue", 10, 0
t_wrong: db "BAD frame", 10, 0
        times 3072 - ($ - $$) db 0
