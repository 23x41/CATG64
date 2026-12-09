#!/usr/bin/env python3
"""Runs JavaScript through lib/js.aa in the emulator and checks what it prints:

    python3 tests/jstest.py

The expected outputs are what node prints for the same lines, except where
this JavaScript differs on purpose (strings are bytes, so "\u00e9".length is 2;
numbers are integers, so JSON.parse("3.75") is 3).
"""
import io, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import CATG64 as C  # noqa: E402

SRC = 0x7000000
prog = C.assemble("MAIN B\n:MAIN\n __JS_RESET C K 0x7000000 __JS_SRCCOPY C __JS_RUN C\nH\n", "<jstest>")

CASES = [
    ("console.log(1+2*3, 10-4, 7%3, 2**10, -5, 7/2|0)",
     "7 6 1 1024 -5 3\n"),
    ("console.log(\"a\"+\"b\", \"x\".length, typeof 1, typeof \"s\", typeof {}, typeof undefined, typeof null, typeof function(){})",
     "ab 1 number string object undefined object function\n"),
    ("var a=[1,2,3]; a.push(4); console.log(a, a.length, a[0], a[9])",
     "[ 1, 2, 3, 4 ] 4 1 undefined\n"),
    ("let o={x:1, y:\"two\", z:[1,2]}; console.log(o, o.x, o[\"y\"])",
     "{ x: 1, y: 'two', z: [ 1, 2 ] } 1 two\n"),
    ("function f(n){ return n<2?n:f(n-1)+f(n-2) } console.log(f(15))",
     "610\n"),
    ("let s=0; for(let i=0;i<10;i++){ if(i==5) continue; s+=i } console.log(s)",
     "40\n"),
    ("let i=0; while(true){ i++; if(i>7) break } console.log(i)",
     "8\n"),
    ("let k=0; do { k+=2 } while(k<9); console.log(k)",
     "10\n"),
    ("function mk(){ let c=0; return function(){ return ++c } } let g=mk(); g(); g(); console.log(g())",
     "3\n"),
    ("const add=(a,b)=>a+b; const sq=x=>x*x; console.log(add(2,3), sq(9), [1,2,3].map(x=>x*2))",
     "5 81 [ 2, 4, 6 ]\n"),
    ("try { throw new Error(\"boom\") } catch(e) { console.log(e.message, e.name, String(e)) } finally { console.log(\"fin\") }",
     "boom Error Error: boom\nfin\n"),
    ("try { null.x } catch(e) { console.log(e instanceof TypeError, e.name) }",
     "true TypeError\n"),
    ("try { undefinedVar } catch(e) { console.log(e.name, e.message) }",
     "ReferenceError undefinedVar is not defined\n"),
    ("let t=`a${1+1}b${\"c\"}`; console.log(t, `plain`)",
     "a2bc plain\n"),
    ("console.log([3,1,2].sort(), [10,9,1].sort((a,b)=>a-b), [1,2,3].reverse())",
     "[ 1, 2, 3 ] [ 1, 9, 10 ] [ 3, 2, 1 ]\n"),
    ("console.log([1,2,3,4].filter(x=>x%2==0), [1,2,3].reduce((a,b)=>a+b,0), [1,2,3].reduce((a,b)=>a+b))",
     "[ 2, 4 ] 6 6\n"),
    ("console.log(\"Hello\".toUpperCase(), \"Hello\".toLowerCase(), \"  hi \".trim()+\"|\", \"a,b,c\".split(\",\"), \"abc\".indexOf(\"c\"))",
     "HELLO hello hi| [ 'a', 'b', 'c' ] 2\n"),
    ("console.log(\"abcdef\".slice(1,3), \"abcdef\".slice(-2), \"abcdef\".substring(4,1), \"ab\".repeat(3), \"5\".padStart(3,\"0\"))",
     "bc ef bcd ababab 005\n"),
    ("console.log(\"a-b-c\".replace(\"-\",\"+\"), \"a-b-c\".replaceAll(\"-\",\"+\"), \"abc\".includes(\"b\"), \"abc\".startsWith(\"ab\"), \"abc\".endsWith(\"bc\"))",
     "a+b-c a+b+c true true true\n"),
    ("console.log(Object.keys({a:1,b:2}), Object.values({a:1,b:2}), Object.entries({a:1}))",
     "[ 'a', 'b' ] [ 1, 2 ] [ [ 'a', 1 ] ]\n"),
    ("let o2={}; for (let k in {p:1,q:2}) o2[k]=k; console.log(o2); for (const v of [7,8]) console.log(v)",
     "{ p: 'p', q: 'q' }\n7\n8\n"),
    ("switch(3){ case 1: console.log(\"one\"); break; case 3: console.log(\"three\"); case 4: console.log(\"four\"); break; default: console.log(\"d\") }",
     "three\nfour\n"),
    ("function P(n){ this.n=n } P.prototype.get=function(){ return this.n }; let p=new P(5); console.log(p.get(), p instanceof P)",
     "5 true\n"),
    ("console.log(Math.max(1,5,3), Math.min(4,2), Math.abs(-7), Math.pow(2,8), Math.sqrt(81), Math.floor(5))",
     "5 2 7 256 9 5\n"),
    ("console.log(parseInt(\"42\"), Number(\"17\"), String(5), Boolean(0), !!\"x\", null ?? 3, 0 || \"y\", 1 && 2)",
     "42 17 5 false true 3 y 2\n"),
    ("console.log(1==1, 1===\"1\", 1==\"1\", null==undefined, null===undefined, [1]+[2], 3>2>1)",
     "true false true true false 12 false\n"),
    ("let x=5; x+=3; x*=2; x-=1; x<<=1; console.log(x, x>>2, -16>>>28, 5&3, 5|3, 5^3, ~5)",
     "30 7 15 1 7 6 -6\n"),
    ("console.log([...\"abc\"], [1,...[2,3],4], Math.max(...[4,9,2]))",
     "[ 'a', 'b', 'c' ] [ 1, 2, 3, 4 ] 9\n"),
    ("let q={a:{b:{c:1}}}; console.log(q?.a?.b?.c, q?.z?.y, q.z?.())",
     "1 undefined undefined\n"),
    ("console.log([1,[2,[3]]], {a:{b:{c:{d:1}}}}, [undefined, null, true], \"str\")",
     "[ 1, [ 2, [ 3 ] ] ] { a: { b: { c: [Object] } } } [ undefined, null, true ] str\n"),
    ("function sum(...xs){ return xs.reduce((a,b)=>a+b,0) } function d(a,b=10){ return a+b } console.log(sum(1,2,3), d(1), d(1,2))",
     "6 11 3\n"),
    ("console.log((255).toString(16), (5).toString(2), [1,2,3].join(\"-\"), [1,2,3].indexOf(2), [1,2].includes(3))",
     "ff 101 1-2-3 1 false\n"),
    ("let arr=[1,2,3,4,5]; console.log(arr.splice(1,2), arr, arr.slice(1), arr.concat([9],10))",
     "[ 2, 3 ] [ 1, 4, 5 ] [ 4, 5 ] [ 1, 4, 5, 9, 10 ]\n"),
    ("let b=function(){ return this.v }.bind({v:42}); console.log(b(), Math.max.apply(null,[1,8,3]), Array.isArray([]), Array.isArray({}))",
     "42 8 true false\n"),
    ("let big=[]; for(let i=0;i<3000;i++) big.push({i:i, s:\"n\"+i}); console.log(big.length, big[2999].s)",
     "3000 n2999\n"),
    ("let str=\"\"; for(let i=0;i<500;i++) str+=i%10; console.log(str.length, str.slice(0,12))",
     "500 012345678901\n"),
    ("let fs=[]; for(let i=0;i<3;i++) fs.push(()=>i); console.log(fs.map(f=>f()))",
     "[ 0, 1, 2 ]\n"),
    ("label: for(let i=0;i<2;i++){ console.log(i) }",
     "0\n1\n"),
    ("var h = {}; h.x = 1; delete h.x; console.log(h, \"x\" in h, h.hasOwnProperty(\"x\"))",
     "{} false false\n"),
    ("console.log([1,2,3].some(x=>x>2), [1,2,3].every(x=>x>0), [1,2,3].find(x=>x>1), [1,2,3].findIndex(x=>x>5))",
     "true true 2 -1\n"),
    ("function thrower(){ throw {code: 7} } try { thrower() } catch(e) { console.log(e.code) }",
     "7\n"),
    ("console.log(typeof console.log, String([1,2]), `${[1,2]}`, {} + \"\")",
     "function 1,2 1,2 [object Object]\n"),
    ("let n=0; const obj={inc(){ n++; return this }}; obj.inc().inc(); console.log(n)",
     "2\n"),
    ("console.log(0x1F, 1e3, 3.7|0, \"10\"*\"2\", \"5\"-2, \"5\"+2)",
     "31 1000 3 20 3 52\n"),
    ("console.log(\"é\".length, \"日本\".length)",
     "2 6\n"),
    ("let x = ;",
     "Uncaught SyntaxError: line 1: unexpected ;\n"),
    ("console.log(1)\nfoo(",
     "Uncaught SyntaxError: line 2: unexpected end of input\n"),
    ("console.log(String(-2), -15 + \"\", [3, -40].join(), (-7).toString(), `${-1}`)",
     "-2 -15 3,-40 -7 -1\n"),
    ("throw 5",
     "Uncaught 5\n"),
    # the collector: ~130 KB strings made and dropped, far more than the 16 MB heap holds
    ("let s=\"x\"; for(let i=0;i<17;i++) s=s+s; let keep=[], objs=[]; for(let i=0;i<300;i++){ let t=s+i; if(i%50==0){ keep.push(t.slice(-4)); objs.push({n:i, a:[i,\"q\"+i]}) } } console.log(s.length, keep, objs[5].a[1], objs.length)",
     "131072 [ 'xxx0', 'xx50', 'x100', 'x150', 'x200', 'x250' ] q250 6\n"),
    ("let s=\"y\"; for(let i=0;i<17;i++) s=s+s; function mk(n){ let v=\"v\"+n; return ()=>v } let fs=[]; for(let i=0;i<200;i++){ let junk=s+i; if(i%40==0) fs.push(mk(i)) } console.log(fs.map(f=>f()))",
     "[ 'v0', 'v40', 'v80', 'v120', 'v160' ]\n"),
    ("let s=\"z\"; for(let i=0;i<17;i++) s=s+s; let m={}; for(let i=0;i<250;i++){ let junk=s+i; m[\"k\"+i]=i*2 } console.log(Object.keys(m).length, m.k0, m.k123, m.k249)",
     "250 0 246 498\n"),
    # lib/jsnet.aa: JSON, promises (their callbacks run after the script), fetch
    ('console.log(JSON.stringify({a:1, b:"two", c:[1,2,{d:null}], e:true, f:false}))',
     '{"a":1,"b":"two","c":[1,2,{"d":null}],"e":true,"f":false}\n'),
    ('console.log(JSON.stringify([undefined, function(){}, 3]), JSON.stringify({u:undefined, f:function(){}, x:1}), JSON.stringify(undefined), JSON.stringify("q\\"\\\\\\n\\t\\u0001"))',
     '[null,null,3] {"x":1} undefined "q\\"\\\\\\n\\t\\u0001"\n'),
    ('console.log(JSON.stringify({a:[1,2], b:{}, c:[]}, null, 2))',
     '{\n  "a": [\n    1,\n    2\n  ],\n  "b": {},\n  "c": []\n}\n'),
    ('console.log(JSON.stringify([1,[2,{x:3}]], null, "--"))',
     '[\n--1,\n--[\n----2,\n----{\n------"x": 3\n----}\n--]\n]\n'),
    ('console.log(JSON.stringify(-42), JSON.stringify(null), JSON.stringify([]), JSON.stringify({}))',
     '-42 null [] {}\n'),
    ('var o = JSON.parse(\' { "a" : [1, -2, 3.75, 4e2, true, false, null], "b": {"c": "x\\\\ny\\\\u0041\\\\u00e9"} } \'); console.log(o.a.join(","), o.b.c, o.b.c.length)',
     '1,-2,3,400,true,false, x\nyAé 6\n'),
    ('console.log(JSON.parse("[]").length, JSON.parse("{}"), JSON.parse(\'"\\\\ud83d\\\\ude00"\').length, JSON.parse(" 7 "))',
     '0 {} 4 7\n'),
    ('for (const t of ["{", "[1,]", "{\\"a\\" 1}", "tru", "\\"abc", "01x", ""]) { try { JSON.parse(t); console.log("parsed", t) } catch (e) { console.log(e.name) } }',
     'SyntaxError\nSyntaxError\nSyntaxError\nSyntaxError\nSyntaxError\nSyntaxError\nSyntaxError\n'),
    ('var s = JSON.stringify({list:[1,2,3], name:"n", deep:{a:{b:{c:[true]}}}}); console.log(s === JSON.stringify(JSON.parse(s)), s)',
     'true {"list":[1,2,3],"name":"n","deep":{"a":{"b":{"c":[true]}}}}\n'),
    ('var a = {}; a.self = a; try { JSON.stringify(a) } catch (e) { console.log(e.name) }',
     'TypeError\n'),
    ('console.log("start"); Promise.resolve(5).then(function(v){ console.log("then", v); return v * 2 }).then(function(v){ console.log("then2", v) }); console.log("end")',
     'start\nend\nthen 5\nthen2 10\n'),
    ('new Promise(function(res, rej){ console.log("executor"); res("ok") }).then(function(v){ console.log("got", v) }); console.log("after")',
     'executor\nafter\ngot ok\n'),
    ('new Promise(function(res, rej){ rej(new Error("bad")) }).then(function(){ console.log("no") }).catch(function(e){ console.log("caught", e.message); return 1 }).then(function(v){ console.log("then", v) })',
     'caught bad\nthen 1\n'),
    ('new Promise(function(){ throw new TypeError("thrown") }).catch(function(e){ console.log(e.name, e.message) })',
     'TypeError thrown\n'),
    ('Promise.reject(3).finally(function(){ console.log("finally") }).catch(function(v){ console.log("still", v) }); Promise.resolve(4).finally(function(){ return 9 }).then(function(v){ console.log("kept", v) })',
     'finally\nstill 3\nkept 4\n'),
    ('Promise.all([1, Promise.resolve(2), new Promise(function(r){ r(3) })]).then(function(v){ console.log(v) }); Promise.all([]).then(function(v){ console.log("empty", v.length) }); Promise.all([Promise.reject("no"), 1]).catch(function(e){ console.log("all failed", e) })',
     'empty 0\n[ 1, 2, 3 ]\nall failed no\n'),
    ('Promise.resolve(1).then(function(){ return Promise.resolve(2).then(function(v){ return v + 10 }) }).then(function(v){ console.log("chained", v) })',
     'chained 12\n'),
    ('var p = Promise.resolve(1); console.log(p instanceof Promise, typeof p.then, Promise.resolve(p) === p); p.then(function(){ throw new Error("in then") }).then(null, function(e){ console.log("second arg", e.message) })',
     'true function true\nsecond arg in then\n'),
    ('var order = []; Promise.resolve().then(function(){ order.push(1) }); Promise.resolve().then(function(){ order.push(2) }).then(function(){ order.push(4); console.log(order.join(",")) }); Promise.resolve().then(function(){ order.push(3) })',
     '1,2,3,4\n'),
    ('try { new Promise(5) } catch (e) { console.log(e.name) }',
     'TypeError\n'),
    ('fetch("nothing.json").then(function(r){ console.log("no") }, function(e){ console.log(e.name, e.message) }); console.log(typeof fetch)',
     'function\nTypeError Failed to fetch\n'),
]


def run(src):
    out = io.BytesIO()
    em = C.Emulator(prog.items, out=out, inp=io.BytesIO())
    b = src.encode("utf-8") + b"\0"
    em.mem[SRC:SRC + len(b)] = b
    why = em.run(3_000_000_000)
    return why, out.getvalue().decode("utf-8", "replace")


bad = 0
for src, want in CASES:
    why, got = run(src)
    good = why == "halted" and got == want
    print(("  ok    " if good else "  FAIL  ") + src.replace("\n", " ")[:90])
    if not good:
        bad += 1
        print("        want " + repr(want) + "\n        got  " + repr(got) + " (" + why + ")")
print("%d of %d failed" % (bad, len(CASES)) if bad else "all %d passed" % len(CASES))
sys.exit(1 if bad else 0)
