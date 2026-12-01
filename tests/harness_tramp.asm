; run_code(entry, data_stack_top) -> final data stack pointer
        BITS 64
        global run_code
        section .text
run_code:
        push rbx
        push rbp
        push r12
        push r13
        push r14
        push r15
        mov rbx, rsi
        call rdi
        mov rax, rbx
        pop r15
        pop r14
        pop r13
        pop r12
        pop rbp
        pop rbx
        ret
        section .note.GNU-stack noalloc noexec nowrite progbits
