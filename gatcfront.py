"""GATC (GATCnux.py 4.3) front end, copied verbatim from GATCnux.py so that
`CATG64.py port` reads GATC programs exactly the way the GATC VM does:
tokenizer, .data/.var/.buf/.str/.table/.const/.include, label resolution
and the initial-value prologue.  The porter itself is in gatcport.py."""
from __future__ import annotations
import os, re
from dataclasses import dataclass
from typing import Optional
OPDEF = [
 ("A","ADD",0x01,False,"(a b -- a+b)"),("B","JMP",0x02,False,"(addr --)"),
 ("C","CALL",0x03,False,"(addr --)"),("D","DUP",0x04,False,"(a -- a a)"),
 ("E","EQ",0x05,False,"(a b -- flag)"),("F","FETCH",0x06,False,"(addr -- val)"),
 ("G","GT",0x07,False,"(a b -- flag)"),("H","HALT",0x08,False,"(--)"),
 ("I","IN",0x09,False,"(-- n)"),("J","JZ",0x0A,False,"(flag addr --)"),
 ("K","LIT",0x0B,True,"(-- n)"),("L","LT",0x0C,False,"(a b -- flag)"),
 ("M","MUL",0x0D,False,"(a b -- a*b)"),("N","NOT",0x0E,False,"(a -- flag)"),
 ("O","OR",0x0F,False,"(a b -- a|b)"),("P","AND",0x10,False,"(a b -- a&b)"),
 ("Q","QUIT",0x11,False,"(code --)"),("R","RET",0x12,False,"(--)"),
 ("S","SUB",0x13,False,"(a b -- a-b)"),("T","STORE",0x14,False,"(val addr --)"),
 ("U","OVER",0x15,False,"(a b -- a b a)"),("V","DIV",0x16,False,"(a b -- a/b)"),
 ("W","PUTC",0x17,False,"(n --)"),("X","XOR",0x18,False,"(a b -- a^b)"),
 ("Y","PUTN",0x19,False,"(n --)"),("Z","SWAP",0x1A,False,"(a b -- b a)"),
 ("_","NOP",0x1B,False,"(--)"),("%","MOD",0x1C,False,"(a b -- a%b)"),
 ("~","NEG",0x1D,False,"(a -- -a)"),("!","DROP",0x1E,False,"(a --)"),
 ("?","GETC",0x1F,False,"(-- n)"),("<","SHL",0x20,False,"(a b -- a<<b)"),
 (">","SHR",0x21,False,"(a b -- a>>b)"),("$","RAND",0x22,False,"(n -- r)"),
 ("+","INC",0x23,False,"(a -- a+1)"),("-","DEC",0x24,False,"(a -- a-1)"),
 ("*","JNZ",0x25,False,"(flag addr --)"),("@","ROT",0x26,False,"(a b c -- b c a)"),
 ("&","NIP",0x27,False,"(a b -- b)"),("=","NE",0x28,False,"(a b -- flag)"),
 ("/","GE",0x29,False,"(a b -- flag)"),("^","LE",0x2A,False,"(a b -- flag)"),
 ("|","MAX",0x2B,False,"(a b -- max)"),(";","MIN",0x2C,False,"(a b -- min)"),
 (".","ABS",0x2D,False,"(a -- |a|)"),(",","DEPTH",0x2E,False,"(-- n)"),
 ("`","TUCK",0x2F,False,"(a b -- b a b)"),("'","PICK",0x30,False,"(n -- x)"),
 ("[","DDUP",0x31,False,"(a b -- a b a b)"),("]","DDROP",0x32,False,"(a b --)"),
 ("{","TOR",0x33,False,"(a --)"),("}","RFROM",0x34,False,"(-- a)"),
 ("\\","INV",0x35,False,"(a -- ~a)"),("(","ZERO",0x36,False,"(-- 0)"),
 (")","ONE",0x37,False,"(-- 1)"),("CR","CR",0x38,False,"(--) newline"),
 ("TSWP","TSWP",0x39,False,"(a b c d -- c d a b)"),("BOOL","BOOL",0x3A,False,"(a -- 0|1)"),
 ("PSTO","PSTO",0x3B,False,"(addr --) mem++"),("UNDER","UNDER",0x3C,False,"(a b -- a a b)"),
 ("RDROP","RDROP",0x3D,False,"(R: a --)"),("NROLL","NROLL",0x3E,False,"(a b c -- c a b)"),
 ("SIGN","SIGN",0x3F,False,"(a -- -1|0|1)"),("MADD","MADD",0x40,False,"(n addr --)"),
]
LETTER_TO_OP={s:n for s,n,*_ in OPDEF if len(s)==1}
NAME_TO_BYTE={n:b for _,n,b,*_ in OPDEF}
BYTE_TO_NAME={b:n for _,n,b,*_ in OPDEF}
BYTE_HAS_IMM={b:i for _,_,b,i,*_ in OPDEF}
LETTER_HAS_IMM={s:i for s,_,_,i,*_ in OPDEF if len(s)==1}
NAME_HAS_IMM={n:i for _,n,_,i,*_ in OPDEF}
ALIASES={n:n for _,n,*_ in OPDEF}
ALIASES.update({"PUSH":"LIT","PRINT":"PUTN","EMIT":"PUTC","LOAD":"FETCH","2DUP":"DDUP","2DROP":"DDROP",">R":"TOR","R>":"RFROM","2SWAP":"TSWP","INVERT":"INV"})
MEM_SIZE=4096
class GATCError(Exception): pass
_seen=set()
def warn(msg):
    key=msg.split(";")[0][:48]
    if key in _seen: return
    _seen.add(key); import sys; print("error: "+msg, file=sys.stderr)
@dataclass
class Token:
    kind:str; value:object; line:int; col:int; file:str=""
@dataclass
class Instr:
    name:str; imm:Optional[int]=None; imm_label:Optional[str]=None; line:int=0
_last_map=[]
def tokenize_aa(src, path="", _depth=0):
    if _depth>16: raise GATCError(f"{path}: .include nested too deeply")
    tokens,i,n,line,col=[],0,len(src),1,1
    where=lambda: f"{os.path.basename(path)+':' if path else 'line '}{line}"
    def peek(k=1):
        j=i+k; return src[j] if j<n else ""
    while i<n:
        ch=src[i]
        if ch in " \t\r":
            i+=1; col+=1; continue
        if ch=="\n":
            i+=1; line+=1; col=1; continue
        if ch=="#":
            while i<n and src[i]!="\n": i+=1; col+=1
            continue
        if ch=='"':
            start=col; i+=1; col+=1; buf=[]
            while i<n and src[i]!='"':
                if src[i]=="\\" and i+1<n:
                    buf.append({"n":"\n","t":"\t","r":"\r","\\":"\\",'"':'"'}.get(src[i+1],src[i+1])); i+=2; col+=2; continue
                if src[i]=="\n": raise GATCError(f"line {line}: unterminated string")
                buf.append(src[i]); i+=1; col+=1
            if i>=n or src[i]!='"': raise GATCError("unterminated string")
            i+=1; col+=1; tokens.append(Token("STR","".join(buf),line,start,path)); continue
        if ch==":":
            start=col; i+=1; col+=1; name=[]
            while i<n and (src[i].isalnum() or src[i]=="_"): name.append(src[i]); i+=1; col+=1
            if not name: raise GATCError("empty label")
            tokens.append(Token("LABEL","".join(name).upper(),line,start,path)); continue
        if ch.isdigit() or (ch=="-" and peek(1).isdigit()):
            start,sign=col,1
            if ch=="-": sign=-1; i+=1; col+=1
            if i<n and src[i]=="0" and peek(1) in "xX":
                i+=2; col+=2; d=[]
                while i<n and src[i] in "0123456789abcdefABCDEF": d.append(src[i]); i+=1; col+=1
                num=sign*int("".join(d),16)
            else:
                d=[]
                while i<n and src[i].isdigit(): d.append(src[i]); i+=1; col+=1
                num=sign*int("".join(d) or "0",10)
            tokens.append(Token("NUM",num,line,start,path)); continue
        if ch=="." and (peek(1).isalpha() or peek(1)=="_"):
            start=col; i+=1; col+=1; w=[]
            while i<n and (src[i].isalnum() or src[i]=="_"): w.append(src[i]); i+=1; col+=1
            d="".join(w).upper()
            if d not in ("DATA","VAR","BUF","STR","TABLE","CONST","INCLUDE"):
                raise GATCError(f"{where()}: unknown directive .{d.lower()}")
            if d=="INCLUDE":
                j=i
                while j<n and src[j] in " \t": j+=1
                if j>=n or src[j]!='"': raise GATCError(f"{where()}: .include needs a \"file name\"")
                k=src.find('"',j+1)
                if k<0: raise GATCError(f"{where()}: unterminated .include name")
                inc=os.path.join(os.path.dirname(path) or ".", src[j+1:k])
                try: itext=open(inc,encoding="utf-8",errors="replace").read()
                except OSError as e: raise GATCError(f"{where()}: cannot .include {src[j+1:k]}: {e.strerror}")
                tokens += tokenize_aa(itext, inc, _depth+1)
                col+=k+1-i; i=k+1; continue
            tokens.append(Token("DIR",d,line,start,path)); continue
        if ch.isalpha() or ch in LETTER_TO_OP:
            start=col
            if ch in LETTER_TO_OP and not (peek(1).isalnum() or peek(1)=="_"):
                tokens.append(Token("OP", ch.upper() if ch.isalpha() else ch, line, start, path)); i+=1; col+=1; continue
            w=[]
            while i<n and (src[i].isalnum() or src[i]=="_"): w.append(src[i]); i+=1; col+=1
            word="".join(w); wu=word.upper()
            if len(word)==1 and (word.upper() if word.isalpha() else word) in LETTER_TO_OP:
                tokens.append(Token("OP", word.upper() if word.isalpha() else word, line, start, path))
            elif wu in ALIASES: tokens.append(Token("NAME", ALIASES[wu], line, start, path))
            else:
                # NAME+3 / NAME-1 (no spaces): address plus an offset
                if i+1<n and src[i] in "+-" and src[i+1].isdigit():
                    sg=src[i]; i+=1; col+=1; d=[]
                    while i<n and src[i].isdigit(): d.append(src[i]); i+=1; col+=1
                    wu=f"{wu}{sg}{int(''.join(d))}"
                tokens.append(Token("IDENT", wu, line, start, path))
            continue
        raise GATCError(f"{where()}:{col}: unexpected {ch!r}")
    return tokens
def _split_ident(s):
    m=re.fullmatch(r"([A-Z0-9_]+?)([+-]\d+)?", s)
    return (m.group(1), int(m.group(2) or 0)) if m else (s, 0)
def _lit(v, line):
    """LIT v, written as LIT |v| NEG when v is negative (DNA/bytecode immediates are unsigned)"""
    v=int(v)
    if v<0: return [Instr("LIT",imm=-v,line=line), Instr("NEG",line=line)]
    return [Instr("LIT",imm=v,line=line)]
def assemble_tokens(tokens):
    program,labels,i=[],{},0
    syms={}                 # .const / data names -> number
    data=[]                 # (name, addr, size, kind)
    inits=[]                # (addr, value-or-label, line)
    region=[0, MEM_SIZE]; here=[0]
    def where(t): return f"{os.path.basename(t.file)+':' if t.file else 'line '}{t.line}"
    def taken(name, t):
        if name in syms or name in labels: raise GATCError(f"{where(t)}: {name} is already defined")
    def value(t, args_ok_labels=False):
        if t.kind=="NUM": return int(t.value)
        if t.kind=="IDENT":
            base,off=_split_ident(str(t.value))
            if base in syms: return syms[base]+off
            if args_ok_labels: return str(t.value)
            raise GATCError(f"{where(t)}: {t.value} is not a constant defined above")
        raise GATCError(f"{where(t)}: expected a number or a constant, got {t.value!r}")
    def alloc(name, size, kind, t):
        if size<0: raise GATCError(f"{where(t)}: negative size for {name}")
        a=here[0]
        if a+size>region[1]:
            raise GATCError(f"{where(t)}: out of data memory: {name} needs {size} cells at {a}, region ends at {region[1]} "
                            f"({a+size-region[1]} too many)")
        here[0]+=size; syms[name]=a; data.append((name,a,size,kind)); return a
    while i<len(tokens):
        tok=tokens[i]
        if tok.kind=="DIR":
            j=i+1
            while j<len(tokens) and tokens[j].line==tok.line and tokens[j].file==tok.file and tokens[j].kind!="DIR": j+=1
            args=tokens[i+1:j]; d=tok.value; i=j
            if d=="DATA":
                if not 1<=len(args)<=2: raise GATCError(f"{where(tok)}: .data START [END]")
                region[0]=value(args[0]); region[1]=value(args[1]) if len(args)>1 else MEM_SIZE
                if not 0<=region[0]<=region[1]<=MEM_SIZE: raise GATCError(f"{where(tok)}: .data range must be inside 0..{MEM_SIZE}")
                here[0]=region[0]; continue
            if not args or args[0].kind!="IDENT" or _split_ident(str(args[0].value))[1]:
                raise GATCError(f"{where(tok)}: .{d.lower()} needs a name (not an opcode name or single letter)")
            name=str(args[0].value); taken(name, tok); rest=args[1:]
            if d=="CONST":
                if len(rest)!=1: raise GATCError(f"{where(tok)}: .const NAME VALUE")
                syms[name]=value(rest[0]); data.append((name,syms[name],0,"const")); continue
            if d=="BUF":
                if len(rest)!=1: raise GATCError(f"{where(tok)}: .buf NAME SIZE")
                alloc(name, value(rest[0]), "buf", tok); continue
            if d=="STR":
                if not rest or rest[0].kind!="STR": raise GATCError(f'{where(tok)}: .str NAME "text" [SIZE]')
                text="".join(str(t.value) for t in rest if t.kind=="STR")
                nums=[t for t in rest if t.kind!="STR"]
                size=max(len(text)+1, value(nums[0]) if nums else 0)
                a=alloc(name, size, "str", tok)
                inits.extend((a+k, ord(c), tok.line) for k,c in enumerate(text)); continue
            if d=="VAR":
                size,vals,explicit=1,[],False
                if rest and rest[0].kind!="OP": size=value(rest[0]); rest=rest[1:]; explicit=True
                if rest:
                    if rest[0].kind!="OP" or rest[0].value!="=": raise GATCError(f"{where(tok)}: .var NAME [SIZE] [= values]")
                    vals=rest[1:]
                tvals=[]
                for t in vals:
                    if t.kind=="STR": tvals.extend(ord(c) for c in str(t.value))
                    else: tvals.append(value(t, True))
                if explicit and len(tvals)>size:
                    raise GATCError(f"{where(tok)}: {name}: {len(tvals)} values for {size} cells")
                size=max(size,len(tvals))
                a=alloc(name, size, "var", tok)
                inits.extend((a+k, v, tok.line) for k,v in enumerate(tvals)); continue
            if d=="TABLE":
                tvals=[]
                for t in rest:
                    if t.kind=="STR": tvals.extend(ord(c) for c in str(t.value))
                    else: tvals.append(value(t, True))
                a=alloc(name, len(tvals), "table", tok)
                inits.extend((a+k, v, tok.line) for k,v in enumerate(tvals)); continue
        if tok.kind=="LABEL":
            if tok.value in labels or tok.value in syms: raise GATCError(f"{where(tok)}: duplicate :{tok.value}")
            labels[str(tok.value)]=len(program); i+=1; continue
        if tok.kind=="STR":
            for ch in str(tok.value):
                program += [Instr("LIT",imm=ord(ch),line=tok.line), Instr("PUTC",line=tok.line)]
            i+=1; continue
        if tok.kind=="NUM":
            program += _lit(tok.value, tok.line); i+=1; continue
        if tok.kind=="IDENT":
            base,off=_split_ident(str(tok.value))
            if base in syms: program += _lit(syms[base]+off, tok.line)
            else: program.append(Instr("LIT",imm_label=str(tok.value),line=tok.line))
            i+=1; continue
        if tok.kind in ("NAME","OP"):
            name = LETTER_TO_OP[str(tok.value)] if tok.kind=="OP" else str(tok.value)
            has = LETTER_HAS_IMM[str(tok.value)] if tok.kind=="OP" else NAME_HAS_IMM[name]
            imm=imm_label=None
            if has:
                if i+1>=len(tokens): raise GATCError(f"{name} needs an operand")
                nxt=tokens[i+1]; i+=2
                if nxt.kind=="NUM": program += _lit(nxt.value, tok.line); continue
                if nxt.kind=="IDENT":
                    base,off=_split_ident(str(nxt.value))
                    if base in syms: program += _lit(syms[base]+off, tok.line); continue
                    imm_label=str(nxt.value)
                else: raise GATCError(f"{where(tok)}: {name} needs number or label")
            else: i+=1
            program.append(Instr(name,imm=imm,imm_label=imm_label,line=tok.line)); continue
        raise GATCError(f"cannot assemble {tok}")
    # prologue: write the initial values, then fall into the program
    pro=[]
    for addr,v,line in inits:
        if isinstance(v,str): pro += [Instr("LIT",imm_label=v,line=line)]
        elif v==0: continue                      # memory starts zeroed
        else: pro += _lit(v, line)
        pro += [Instr("LIT",imm=addr,line=line), Instr("STORE",line=line)]
    if pro:
        labels={k:v+len(pro) for k,v in labels.items()}
        program=pro+program
    global _last_map
    _last_map=data+[("(free)",here[0],region[1]-here[0],"free")]
    return program, dict(labels, **{"\0syms":syms})
def resolve(program, labels):
    syms=labels.pop("\0syms", {})
    out=[]
    for ins in program:
        if ins.imm_label is not None:
            base,off=_split_ident(ins.imm_label)
            if base in labels: v=labels[base]+off
            elif base in syms: v=syms[base]+off
            else: raise GATCError(f"line {ins.line}: unknown label :{ins.imm_label}")
            if v<0: raise GATCError(f"line {ins.line}: {ins.imm_label} is negative - define negative constants before use")
            out.append(Instr(ins.name, imm=v, line=ins.line))
        else: out.append(ins)
    return out
