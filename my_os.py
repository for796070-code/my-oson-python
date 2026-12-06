#!/usr/bin/env python3
"""
MyOS 1.0 — terminal toy OS
GFUB bootloader · msh shell (ml grub) · /myos filesystem
neofetch-style /os · /info · calculator · zcop editor · MLG
"""

import os, sys, json, time, math, re, shutil, platform
from pathlib import Path

os.system("")  # ANSI в Windows

class C:
    RESET="\033[0m"; BOLD="\033[1m"; DIM="\033[2m"; ITALIC="\033[3m"
    RED="\033[91m"; GREEN="\033[92m"; YELLOW="\033[93m"; BLUE="\033[94m"
    MAGENTA="\033[95m"; CYAN="\033[96m"; WHITE="\033[97m"; GRAY="\033[90m"

BASE = Path(sys.executable).parent / "myos" if getattr(sys, "frozen", False) \
       else Path.cwd() / "myos"
HOME = BASE / "home"

BANNER = r"""
   ███╗   ███╗██╗   ██╗ ██████╗ ███████╗
   ████╗ ████║╚██╗ ██╔╝██╔═══██╗██╔════╝
   ██╔████╔██║ ╚████╔╝ ██║   ██║███████╗
   ██║╚██╔╝██║  ╚██╔╝  ██║   ██║╚════██║
   ██║ ╚═╝ ██║   ██║   ╚██████╔╝███████║
   ╚═╝     ╚═╝   ╚═╝    ╚═════╝ ╚══════╝
        MyOS v1.0  ·  ml grub kernel
"""

def clear():  print("\033[2J\033[H", end="")
def hr(ch="─", n=58, color=C.CYAN): print(color + ch*n + C.RESET)

def progress(label, duration=1.0, color=C.CYAN, width=38):
    for i in range(width + 1):
        filled = "█" * i
        empty  = "░" * (width - i)
        pct    = int(i / width * 100)
        sys.stdout.write(
            f"\r  {color}{label:<20}{C.RESET} "
            f"{color}{filled}{C.GRAY}{empty}{C.RESET} {pct:3d}%")
        sys.stdout.flush()
        time.sleep(duration / width)
    print()

# ═══════════════════════════════════════════════════════════════════
#  MLG — встроенный интерпретатор
#  import MLG
#  var name = "value";        (изменяемая)
#  private name = "value";    (неизменяемая)
#  name = "other";            (переприсвоение изменяемой)
#  input("prompt")            (запрос ввода)
#  print() { expr };
#  return expr;
#  end function();
#  expr: строки, числа, переменные, + - * /, скобки
# ═══════════════════════════════════════════════════════════════════
class MLG:
    KEYWORDS = {"import", "print", "return", "end", "function",
                "var", "private", "input"}
    HIGHLIGHT_KW = ["import", "print", "return", "end", "function",
                    "var", "private", "input"]

    @staticmethod
    def _tokenize(src):
        toks, i, line = [], 0, 1
        while i < len(src):
            c = src[i]
            if c in " \t\r": i += 1; continue
            if c == "\n":    i += 1; line += 1; continue
            if src[i:i+2] == "//":
                while i < len(src) and src[i] != "\n": i += 1
                continue
            if c == '"':
                i += 1; buf = []
                while i < len(src) and src[i] != '"':
                    if src[i] == "\\" and i + 1 < len(src):
                        buf.append({"n":"\n","t":"\t"}.get(src[i+1], src[i+1]))
                        i += 2
                    else:
                        buf.append(src[i]); i += 1
                if i >= len(src):
                    raise SyntaxError(f"L{line}: незакрытая строка")
                i += 1
                toks.append(("STRING", "".join(buf), line))
                continue
            if c.isalpha() or c == "_":
                s = i
                while i < len(src) and (src[i].isalnum() or src[i] == "_"):
                    i += 1
                txt = src[s:i]
                toks.append(("KEYWORD" if txt in MLG.KEYWORDS else "IDENT",
                             txt, line))
                continue
            if c.isdigit():
                s = i
                while i < len(src) and (src[i].isdigit() or src[i] == "."):
                    i += 1
                txt = src[s:i]
                toks.append(("NUMBER",
                             float(txt) if "." in txt else int(txt), line))
                continue
            if c in "(){};=,":
                toks.append(("PUNCT", c, line)); i += 1; continue
            if c in "+-*/":
                toks.append(("OP", c, line)); i += 1; continue
            raise SyntaxError(f"L{line}: неизвестный символ {c!r}")
        toks.append(("EOF", None, line))
        return toks

    @classmethod
    def run(cls, src, output=print, input_fn=None):
        if input_fn is None:
            input_fn = input
        toks = cls._tokenize(src)
        pos = [0]
        vars_ = {}
        consts = set()

        def peek(): return toks[pos[0]]
        def adv():
            t = toks[pos[0]]; pos[0] += 1; return t
        def expect(ty, val=None):
            t = peek()
            if t[0] != ty or (val is not None and t[1] != val):
                raise SyntaxError(
                    f"L{t[2]}: ждали {ty} {val!r}, получили {t[0]} {t[1]!r}")
            return adv()

        def atom():
            t = peek()
            if t[0] == "STRING": adv(); return t[1]
            if t[0] == "NUMBER": adv(); return t[1]
            if t[0] == "IDENT":
                adv()
                if t[1] not in vars_:
                    raise RuntimeError(f"L{t[2]}: неизвестная переменная {t[1]!r}")
                return vars_[t[1]]
            if t[0] == "KEYWORD" and t[1] == "input":
                adv()
                expect("PUNCT", "(")
                prompt = ""
                if peek()[0] == "STRING":
                    prompt = adv()[1]
                expect("PUNCT", ")")
                return input_fn(prompt)
            if t[0] == "PUNCT" and t[1] == "(":
                adv(); v = expr(); expect("PUNCT", ")"); return v
            raise SyntaxError(
                f"L{t[2]}: ожидалось значение, получено {t[0]} {t[1]!r}")

        def term():
            v = atom()
            while peek()[0] == "OP" and peek()[1] in ("*", "/"):
                op = adv()[1]
                r = atom()
                if op == "*":
                    v = v * r
                else:
                    if r == 0:
                        raise RuntimeError("деление на ноль")
                    v = v / r
            return v

        def expr():
            v = term()
            while peek()[0] == "OP" and peek()[1] in ("+", "-"):
                op = adv()[1]
                r = term()
                if op == "+":
                    if isinstance(v, str) or isinstance(r, str):
                        v = MLG._tostr(v) + MLG._tostr(r)
                    else:
                        v = v + r
                else:
                    v = v - r
            return v

        while peek()[0] != "EOF":
            t = peek()
            if t[0] == "KEYWORD" and t[1] == "import":
                adv(); expect("IDENT"); continue
            if t[0] == "KEYWORD" and t[1] == "print":
                adv()
                expect("PUNCT", "("); expect("PUNCT", ")")
                expect("PUNCT", "{")
                v = expr()
                expect("PUNCT", "}")
                expect("PUNCT", ";")
                output(MLG._tostr(v))
                continue
            if t[0] == "KEYWORD" and t[1] in ("var", "private"):
                is_const = t[1] == "private"
                adv()
                name = expect("IDENT")[1]
                expect("PUNCT", "=")
                v = expr()
                expect("PUNCT", ";")
                vars_[name] = v
                if is_const:
                    consts.add(name)
                continue
            if t[0] == "IDENT":
                name = adv()[1]
                expect("PUNCT", "=")
                v = expr()
                expect("PUNCT", ";")
                if name not in vars_:
                    raise RuntimeError(
                        f"L{t[2]}: переменная {name!r} не объявлена "
                        f"(используйте var {name} = ...;)")
                if name in consts:
                    raise RuntimeError(
                        f"L{t[2]}: нельзя менять private-переменную {name!r}")
                vars_[name] = v
                continue
            if t[0] == "KEYWORD" and t[1] == "return":
                adv(); expr(); expect("PUNCT", ";"); continue
            if t[0] == "KEYWORD" and t[1] == "end":
                adv(); expect("KEYWORD", "function")
                expect("PUNCT", "("); expect("PUNCT", ")")
                expect("PUNCT", ";")
                continue
            raise SyntaxError(f"L{t[2]}: неожиданный {t[0]} {t[1]!r}")

    @staticmethod
    def _tostr(v):
        if v is None: return "null"
        if v is True:  return "true"
        if v is False: return "false"
        if isinstance(v, float) and v.is_integer(): return str(int(v))
        return str(v)

# ── подсветка .mlg ──────────────────────────────────────────────────
_MLG_HL = re.compile(
    r'("(?:\\.|[^"\\])*")'
    r'|(//.*$)'
    r'|\b(import|print|return|end|function|var|private|input)\b'
    r'|\b(\d+(?:\.\d+)?)\b'
)

def highlight_mlg(line):
    out, pos = [], 0
    for m in _MLG_HL.finditer(line):
        out.append(line[pos:m.start()])
        if m.group(1):   out.append(f"{C.GREEN}{m.group(1)}{C.RESET}")
        elif m.group(2): out.append(f"{C.GRAY}{m.group(2)}{C.RESET}")
        elif m.group(3): out.append(f"{C.CYAN}{C.BOLD}{m.group(3)}{C.RESET}")
        elif m.group(4): out.append(f"{C.YELLOW}{m.group(4)}{C.RESET}")
        pos = m.end()
    out.append(line[pos:])
    return "".join(out)

# ── input с Tab-автодополнением ─────────────────────────────────────
def line_input(prompt, keywords=None):
    keywords = keywords or []
    if os.name != "nt":
        try:
            import readline
            def completer(text, state):
                matches = [k for k in keywords if k.startswith(text)]
                return matches[state] if state < len(matches) else None
            readline.set_completer(completer)
            readline.parse_and_bind("tab: complete")
            readline.set_completer_delims(" \t\n(){};=,")
        except ImportError:
            pass
        return input(prompt)

    try:
        import msvcrt
    except ImportError:
        return input(prompt)

    sys.stdout.write(prompt); sys.stdout.flush()
    buf = []
    while True:
        ch = msvcrt.getwch()
        if ch in ("\r", "\n"):
            sys.stdout.write("\n"); sys.stdout.flush()
            return "".join(buf)
        if ch in ("\x00", "\xe0"):
            msvcrt.getwch()  # проглотить стрелку
            continue
        if ch == "\t":
            m = re.search(r"[A-Za-z_]\w*$", "".join(buf))
            if not m:
                continue
            prefix = m.group(0)
            matches = [k for k in keywords if k.startswith(prefix)]
            if len(matches) == 1:
                rest = matches[0][len(prefix):]
                buf.extend(rest)
                sys.stdout.write(rest); sys.stdout.flush()
            elif len(matches) > 1:
                sys.stdout.write("\n  " + "  ".join(matches) + "\n" + prompt
                                 + "".join(buf))
                sys.stdout.flush()
            continue
        if ch == "\x08":
            if buf:
                buf.pop()
                sys.stdout.write("\b \b"); sys.stdout.flush()
            continue
        if ch == "\x03":
            print(); raise KeyboardInterrupt()
        buf.append(ch)
        sys.stdout.write(ch); sys.stdout.flush()

# ── filesystem init ─────────────────────────────────────────────────
def init_fs():
    BASE.mkdir(exist_ok=True)
    HOME.mkdir(exist_ok=True)
    (BASE / "system").mkdir(exist_ok=True)
    welcome = HOME / "welcome.txt"
    if not welcome.exists():
        welcome.write_text(
            "Welcome to MyOS!\n"
            "  /help           — command list\n"
            "  /os             — system info\n"
            "  /info           — status\n"
            "  1+3             — calculator\n"
            "  zcop n.txt      — editor\n"
            "  mlg hello.mlg   — run MLG script\n"
        )
    hello = HOME / "hello.mlg"
    if not hello.exists():
        hello.write_text(
            'import MLG\n'
            'print() { "hello world" };\n'
            'var name = input("What is your name? ");\n'
            'print() { "Hello, " + name + "!" };\n'
            'private version = 1.0;\n'
            'print() { "You are on MyOS " + version };\n'
            'return 0;\n'
            'end function();\n'
        )
    cfg = BASE / "system" / "config.json"
    if not cfg.exists():
        cfg.write_text(json.dumps(
            {"version": "1.0", "kernel": "ml-grub 1.0"}, indent=2))

# ── GFUB ────────────────────────────────────────────────────────────
def gfub():
    options = [
        ("MyOS (default)",   "ml grub kernel 1.0"),
        ("MyOS (safe mode)", "ml grub kernel 1.0 --safe"),
        ("Shell only",       "/bin/sh"),
        ("Reboot",           "warm reset"),
    ]
    while True:
        clear()
        print(BANNER)
        hr("━")
        print(f"  {C.BOLD}{C.WHITE}GFUB{C.RESET}  ·  {C.GRAY}ml grub bootloader  v1.0{C.RESET}")
        hr("━")
        print()
        for i, (name, desc) in enumerate(options):
            marker = f"{C.GREEN}▶{C.RESET}" if i == 0 else " "
            print(f"    {marker} {C.BOLD}[{i+1}]{C.RESET} "
                  f"{name:<22} {C.GRAY}{desc}{C.RESET}")
        print()
        hr("━")
        try:
            choice = input(f"  {C.CYAN}GFUB>{C.RESET} ").strip()
        except (EOFError, KeyboardInterrupt):
            choice = ""
        if choice.lower() in ("q", "quit", "exit"):
            clear(); sys.exit(0)
        if choice == "": choice = "1"
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(options): return options[idx]
        except ValueError:
            for o in options:
                if choice.lower() in o[0].lower(): return o

def boot(option):
    clear()
    print(BANNER)
    hr("━")
    print(f"  {C.GRAY}GFUB: loading '{option[0]}' ...{C.RESET}\n")
    time.sleep(0.2)
    progress("Loading kernel",   0.7, C.CYAN)
    progress("Mounting /myos",   0.6, C.GREEN)
    progress("Starting msh",     0.5, C.YELLOW)
    progress("Init zcop",        0.4, C.MAGENTA)
    progress("Loading MLG",      0.4, C.CYAN)
    progress("Starting services",0.4, C.GREEN)
    print()
    print(f"  {C.GREEN}✓ Boot complete.{C.RESET}  "
          f"{C.GRAY}Press ENTER to enter shell…{C.RESET}")
    try: input()
    except EOFError: pass

def shutdown_seq():
    print()
    progress("Stopping services", 0.5, C.YELLOW)
    progress("Unmounting /myos",  0.4, C.CYAN)
    progress("Saving state",      0.4, C.GREEN)
    progress("Power off",         0.3, C.RED)

# ── shell ──────────────────────────────────────────────────────────
class MyOS:
    def __init__(self):
        self.base = BASE
        self.boot_time = time.time()
        self.cwd = HOME
        self.running = True

    def resolve(self, p):
        if p.startswith("/"):
            return (self.base / p.lstrip("/")).resolve()
        return (self.cwd / p).resolve()

    def safe(self, p):
        try: p.relative_to(self.base); return True
        except ValueError: return False

    def prompt(self):
        try:
            rel = self.cwd.relative_to(self.base)
            ps  = "/" if str(rel) == "." else "/" + str(rel)
        except ValueError:
            ps = "?"
        return (f"{C.GREEN}{C.BOLD}myos{C.RESET}"
                f"{C.GRAY}:{C.RESET}{C.BLUE}{ps}{C.RESET}{C.GRAY}${C.RESET} ")

    def execute(self, line):
        parts = line.split()
        cmd, args = parts[0], parts[1:]

        if cmd == "cd":           self.cd(args)
        elif cmd == "/ls":        self.ls(args)
        elif cmd == "/del":       self.delete(args)
        elif cmd == "/pwd":       print(self.cwd)
        elif cmd == "/os":        self.cmd_os()
        elif cmd == "/info":      self.cmd_info()
        elif cmd == "/help":      self.help()
        elif cmd == "/mkdir":     self.mkdir(args)
        elif cmd == "/cat":       self.cat(args)
        elif cmd == "/clear":     clear()
        elif cmd == "zcop":       self.zcop(args[0] if args else None)
        elif cmd == "mlg":        self.cmd_mlg(args)
        elif cmd in ("/off", "exit", "quit", "/exit"):
            self.cmd_off()
        else:
            res = self.try_calc(line)
            if res is not None:
                print(f"{C.GREEN}={C.RESET} {C.BOLD}{res}{C.RESET}")
            else:
                print(f"{C.RED}msh: command not found: {cmd}{C.RESET}")

    def cd(self, args):
        if not args:
            target = HOME
        else:
            a = args[0]
            if a == "..":          target = self.cwd.parent
            elif a.startswith("/"):target = self.resolve(a)
            else:                  target = (self.cwd / a).resolve()
        if not self.safe(target):
            print(f"{C.RED}cd: access denied (outside /myos){C.RESET}"); return
        if not target.is_dir():
            print(f"{C.RED}cd: no such directory{C.RESET}"); return
        self.cwd = target

    def ls(self, args):
        target = self.resolve(args[0]) if args else self.cwd
        if not target.exists():
            print(f"{C.RED}/ls: not found{C.RESET}"); return
        if target.is_file():
            print(target.name); return
        entries = sorted(target.iterdir(),
                         key=lambda p: (not p.is_dir(), p.name.lower()))
        if not entries:
            print(f"{C.GRAY}(empty){C.RESET}"); return
        for p in entries:
            if p.is_dir():
                print(f"{C.BLUE}{C.BOLD}{p.name}/{C.RESET}")
            else:
                print(f"{p.name:<40} {C.GRAY}{p.stat().st_size} B{C.RESET}")

    def mkdir(self, args):
        if not args:
            print(f"{C.RED}/mkdir: need name{C.RESET}"); return
        t = self.resolve(args[0])
        if not self.safe(t):
            print(f"{C.RED}/mkdir: access denied{C.RESET}"); return
        t.mkdir(parents=True, exist_ok=True)
        print(f"{C.GREEN}created {t.name}/{C.RESET}")

    def delete(self, args):
        if not args:
            print(f"{C.RED}/del: need filename{C.RESET}"); return
        t = self.resolve(args[0])
        if not self.safe(t):
            print(f"{C.RED}/del: access denied{C.RESET}"); return
        if not t.exists():
            print(f"{C.RED}/del: not found{C.RESET}"); return
        try:
            (shutil.rmtree(t) if t.is_dir() else t.unlink())
            print(f"{C.GREEN}deleted {t.name}{C.RESET}")
        except Exception as e:
            print(f"{C.RED}/del: {e}{C.RESET}")

    def cat(self, args):
        if not args:
            print(f"{C.RED}/cat: need file{C.RESET}"); return
        t = self.resolve(args[0])
        if not t.is_file():
            print(f"{C.RED}/cat: not found{C.RESET}"); return
        try: print(t.read_text())
        except Exception as e:
            print(f"{C.RED}/cat: {e}{C.RESET}")

    def cmd_mlg(self, args):
        if not args:
            print(f"{C.RED}mlg: нужно имя файла{C.RESET}"); return
        path = self.resolve(args[0])
        if not self.safe(path):
            print(f"{C.RED}mlg: доступ запрещён{C.RESET}"); return
        if not path.is_file():
            print(f"{C.RED}mlg: файл не найден: {args[0]}{C.RESET}"); return
        try:
            src = path.read_text(encoding="utf-8")
            MLG.run(src, output=lambda s: print(s), input_fn=input)
        except SyntaxError as e:
            print(f"{C.RED}mlg: {e}{C.RESET}")
        except Exception as e:
            print(f"{C.RED}mlg: ошибка: {e}{C.RESET}")

    def try_calc(self, expr):
        s = expr.replace("^", "**")
        if not re.fullmatch(r"[\d\s\.\+\-\*\/\(\)\%]+", s):
            return None
        if not re.search(r"[\+\-\*\/\%]", s):
            return None
        try:
            r = eval(s, {"__builtins__": {}}, {})
            if isinstance(r, float):
                r = int(r) if r.is_integer() else round(r, 10)
            return r
        except Exception:
            return None

    def cmd_os(self):
        logo = [
            f"{C.CYAN}    ╔╦╗╦ ╦╔═╗╔═╗{C.RESET}",
            f"{C.CYAN}    ║║║╚╦╝║ ║╚═╗{C.RESET}",
            f"{C.CYAN}    ╩ ╩ ╩ ╚═╝╚═╝{C.RESET}",
            f"{C.CYAN}    {C.GRAY}terminal os{C.RESET}",
            f"{C.CYAN}    {C.GRAY}───────────{C.RESET}",
            f"{C.CYAN}    {C.GRAY}ml grub{C.RESET}",
        ]
        info = [
            f"{C.CYAN}{C.BOLD}user{C.RESET}@{C.CYAN}{C.BOLD}myos{C.RESET}",
            f"{C.GRAY}{'─'*26}{C.RESET}",
            f"{C.CYAN}OS{C.RESET}      : MyOS 1.0",
            f"{C.CYAN}Kernel{C.RESET}  : ml-grub 1.0",
            f"{C.CYAN}Uptime{C.RESET}  : {self.fmt_uptime()}",
            f"{C.CYAN}Shell{C.RESET}   : msh 1.0",
            f"{C.CYAN}MLG{C.RESET}     : 1.0",
            f"{C.CYAN}Python{C.RESET}  : {platform.python_version()}",
            f"{C.CYAN}CPU{C.RESET}     : {os.cpu_count()} cores",
            f"{C.CYAN}Memory{C.RESET}  : {self.mem()}",
            f"{C.CYAN}Disk{C.RESET}    : {self.disk()}",
            f"{C.CYAN}Term{C.RESET}    : {os.environ.get('TERM','unknown')}",
        ]
        n = max(len(logo), len(info))
        for i in range(n):
            l = logo[i] if i < len(logo) else " " * 24
            r = info[i] if i < len(info) else ""
            print(f"{l}  {r}")

    def cmd_info(self):
        hr("═", 50)
        print(f"{C.BOLD}  MyOS — System Status{C.RESET}")
        hr("═", 50)
        rows = [
            ("Status",    f"{C.GREEN}RUNNING{C.RESET}"),
            ("PID",       os.getpid()),
            ("Uptime",    self.fmt_uptime()),
            ("Shell",     "msh 1.0 (ml grub)"),
            ("CWD",       str(self.cwd)),
            ("Base",      str(self.base)),
            ("Python",    platform.python_version()),
            ("Platform",  f"{platform.system()} {platform.release()}"),
            ("CPU cores", os.cpu_count()),
            ("Memory",    self.mem()),
            ("Files/Dirs", self.count_fs()),
        ]
        for k, v in rows:
            print(f"  {C.GREEN}●{C.RESET} {k:<12}: {v}")
        hr("═", 50)

    def count_fs(self):
        try:
            files = sum(1 for p in self.base.rglob("*") if p.is_file())
            dirs  = sum(1 for p in self.base.rglob("*") if p.is_dir())
            return f"{files} / {dirs}"
        except Exception:
            return "n/a"

    def mem(self):
        try:
            with open("/proc/meminfo") as f:
                d = {}
                for ln in f.readlines()[:3]:
                    k, v = ln.split(":")
                    d[k] = int(v.strip().split()[0])
            tot = d["MemTotal"] // 1024
            used = (d["MemTotal"] - d["MemAvailable"]) // 1024
            return f"{used} MiB / {tot} MiB"
        except Exception:
            return "n/a"

    def disk(self):
        try:
            u = shutil.disk_usage(str(self.base))
            return (f"{u.used//2**30} GiB used / "
                    f"{u.total//2**30} GiB total")
        except Exception:
            return "n/a"

    def fmt_uptime(self):
        s = int(time.time() - self.boot_time)
        h, r = divmod(s, 3600); m, s = divmod(r, 60)
        parts = ([f"{h}h"] if h else []) + ([f"{m}m"] if m else []) + [f"{s}s"]
        return " ".join(parts)

    def cmd_off(self):
        print(f"\n{C.YELLOW}Shutting down MyOS…{C.RESET}")
        shutdown_seq()
        print(f"\n  {C.CYAN}{C.BOLD}Goodbye.{C.RESET}\n")
        self.running = False

    def zcop(self, name):
        if not name:
            print(f"{C.RED}zcop: need filename{C.RESET}"); return
        path = self.resolve(name)
        if not self.safe(path):
            print(f"{C.RED}zcop: access denied{C.RESET}"); return

        is_mlg = name.lower().endswith(".mlg")
        kw = MLG.HIGHLIGHT_KW if is_mlg else []

        buf = path.read_text().splitlines() if path.exists() else []
        clear()
        hr("═", 50)
        print(f"{C.BOLD}  zcop{C.RESET}  ·  {C.CYAN}{name}{C.RESET}"
              + (f"  {C.GRAY}[MLG]{C.RESET}" if is_mlg else ""))
        hr("═", 50)
        print(f"{C.GRAY}  /save  сохранить    /exit  выйти{C.RESET}")
        print(f"{C.GRAY}  /view  буфер       /clear очистить{C.RESET}")
        if is_mlg:
            print(f"{C.GRAY}  Tab = автодополнение ключевых слов{C.RESET}")
        hr("─", 50)
        for i, ln in enumerate(buf, 1):
            shown = highlight_mlg(ln) if is_mlg else ln
            print(f"  {C.GRAY}{i:3d}│{C.RESET} {shown}")

        while True:
            try:
                ln = line_input(f"  {C.CYAN}{len(buf)+1:3d}│{C.RESET} ", kw)
            except (EOFError, KeyboardInterrupt):
                print(); break
            if ln == "/save":
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("\n".join(buf) + ("\n" if buf else ""))
                print(f"  {C.GREEN}saved → {path.name}{C.RESET}")
            elif ln == "/exit":
                break
            elif ln == "/view":
                for i, l in enumerate(buf, 1):
                    shown = highlight_mlg(l) if is_mlg else l
                    print(f"  {C.GRAY}{i:3d}│{C.RESET} {shown}")
            elif ln == "/clear":
                buf = []
                print(f"  {C.YELLOW}buffer cleared{C.RESET}")
            else:
                buf.append(ln)
        hr("═", 50)
        print(f"  {C.GRAY}zcop closed{C.RESET}")

    def help(self):
        hr("═", 56)
        print(f"{C.BOLD}  MyOS — command reference (ml grub){C.RESET}")
        hr("═", 56)
        rows = [
            ("cd <dir>",     "change directory (cd .. to go up)"),
            ("/ls [dir]",    "list files and folders"),
            ("/del <name>",  "delete file or folder"),
            ("/mkdir <dir>", "create folder"),
            ("/cat <file>",  "show file contents"),
            ("/pwd",         "current directory"),
            ("/os",          "system info (neofetch style)"),
            ("/info",        "system status"),
            ("/help",        "this help"),
            ("/clear",       "clear screen"),
            ("/off",         "shut down MyOS"),
            ("zcop <file>",  "text editor (.mlg = подсветка + Tab)"),
            ("mlg <file>",   "run MLG script"),
            ("1+3",          "built-in calculator"),
        ]
        for c, d in rows:
            print(f"  {C.GREEN}{c:<15}{C.RESET} {d}")
        hr("═", 56)

def main():
    try: import readline  # noqa
    except ImportError: pass

    init_fs()
    opt = gfub()
    boot(opt)

    sh = MyOS()
    clear()
    print(f"{C.CYAN}{C.BOLD}Welcome to MyOS{C.RESET} "
          f"{C.GRAY}— type {C.GREEN}/help{C.RESET}{C.GRAY} for commands{C.RESET}\n")
    while sh.running:
        try:
            line = input(sh.prompt()).strip()
        except (EOFError, KeyboardInterrupt):
            print(); continue
        if not line:
            continue
        try:
            sh.execute(line)
        except Exception as e:
            print(f"{C.RED}msh: {e}{C.RESET}")

if __name__ == "__main__":
    main()