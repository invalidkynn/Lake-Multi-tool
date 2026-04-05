import subprocess, sys, importlib, importlib.util

# ══════════════════════════════════════════════════════════════
# AUTO-INSTALLER
# ══════════════════════════════════════════════════════════════
REQUIRED = {
    "curl_cffi": "curl_cffi",
    "colorama":  "colorama",
    "requests":  "requests",
}

def auto_install():
    missing = [(i, p) for i, p in REQUIRED.items()
               if not importlib.util.find_spec(i)]
    if not missing:
        return
    print(f"\n[LAKE] Missing packages: {', '.join(p for _,p in missing)}")
    print("[LAKE] Auto-installing...\n")
    for imp, pkg in missing:
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", pkg, "-q"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            print(f"  [v] {pkg}")
        except subprocess.CalledProcessError:
            print(f"  [✗] {pkg}  ← install manually: pip install {pkg}")
    print()

auto_install()

# ══════════════════════════════════════════════════════════════
# IMPORTS
# ══════════════════════════════════════════════════════════════
import random, string, os, threading, time, asyncio
from datetime import datetime
from colorama import Fore, Style, init
import requests

try:
    from curl_cffi import requests as cffi_requests
    from curl_cffi.requests import AsyncSession
    CFFI_OK = True
except ImportError:
    CFFI_OK = False

init(autoreset=True)

# ══════════════════════════════════════════════════════════════
# SHARED CONFIG
# ══════════════════════════════════════════════════════════════
WEBHOOK_URL       = "-"
INSTAGRAM_SESSION = "-"
DISCORD_TOKEN     = "-"
PROXY_FILE        = "proxies.txt"

IG_USER_FILE = "users.txt";        IG_SAVE_FILE = "available_ig.txt"
TT_USER_FILE = "usernames.txt";    TT_SAVE_FILE = "available_tt.txt"
DC_USER_FILE = "discord_users.txt"; DC_SAVE_FILE = "available_dc.txt"

# ══════════════════════════════════════════════════════════════
# UI HELPERS
# ══════════════════════════════════════════════════════════════
def clear():  os.system("cls" if os.name == "nt" else "clear")

def banner():
    print(Fore.MAGENTA + Style.BRIGHT + "    ╔" + "═"*50 + "╗")
    print(Fore.MAGENTA + Style.BRIGHT + "    ║" + Fore.CYAN  + "               LAKE MULTI-TOOL                    " + Fore.MAGENTA + "║")
    print(Fore.MAGENTA + Style.BRIGHT + "    ║" + Fore.WHITE + "              @jxyv | discord                     " + Fore.MAGENTA + "║")
    print(Fore.MAGENTA + Style.BRIGHT + "    ╚" + "═"*50 + "╝")

def section(title):
    bar = "─" * max(0, 46 - len(title))
    print(f"\n{Fore.MAGENTA}    ── {Fore.CYAN}{title} {Fore.MAGENTA}{bar}")

def opt(num, label, hint=""):
    h = f"  {Fore.MAGENTA}·{Fore.WHITE} {hint}" if hint else ""
    print(f"{Fore.MAGENTA}    [{Fore.CYAN}{num}{Fore.MAGENTA}] {Fore.WHITE}{label}{h}")

def ask(prompt):
    return input(f"\n{Fore.CYAN}    >> {Fore.WHITE}{prompt}")

def yn(prompt):
    return ask(prompt + " (y/n): ").strip().lower() == "y"

def print_result(idx, total, username, status):
    tag = f"[{idx:>4}/{total}]"
    name = f"@{username:<22}"
    if   status == "AVAILABLE":   print(f"{Fore.GREEN}    {tag} v  {name}")
    elif status == "TAKEN":       print(f"{Fore.RED}    {tag} x  {name}")
    elif status == "RATE_LIMIT":  print(f"{Fore.YELLOW}    {tag} [!]   {name}  rate limited")
    elif status == "INVALID":     print(f"{Fore.MAGENTA}    {tag} -   {name}  invalid")
    else:                         print(f"{Fore.YELLOW}    {tag} ?   {name}  {status}")

def print_final(stats, elapsed, rotator=None):
    checked   = stats.get("checked", 0)
    available = stats.get("available", 0)
    taken     = stats.get("taken", 0)
    errors    = stats.get("errors", 0)
    cpm       = checked / max(elapsed / 60, 0.01)
    hit_rate  = f"{100 * available / max(checked, 1):.1f}%"
    mins      = int(elapsed // 60)
    secs      = int(elapsed % 60)
    elapsed_s = f"{mins}m {secs}s" if mins else f"{secs}s"

    w = 44
    print(f"\n{Fore.MAGENTA}    {'─' * w}")
    print(f"{Fore.MAGENTA}    {'SESSION RESULTS':^{w}}")
    print(f"{Fore.MAGENTA}    {'─' * w}")
    print(f"{Fore.WHITE}    {'checked':<14}{Style.BRIGHT}{checked}")
    print(f"{Style.RESET_ALL}{Fore.GREEN}    {'available':<14}{Style.BRIGHT}{available}{Style.RESET_ALL}{Fore.MAGENTA + Style.DIM}  ({hit_rate} hit rate)")
    print(f"{Style.RESET_ALL}{Fore.RED}    {'taken':<14}{Style.BRIGHT}{taken}")
    print(f"{Style.RESET_ALL}{Fore.YELLOW}    {'errors':<14}{Style.BRIGHT}{errors}")
    print(f"{Style.RESET_ALL}{Fore.CYAN}    {'speed':<14}{Style.BRIGHT}{cpm:.1f}{Style.RESET_ALL}{Fore.MAGENTA + Style.DIM} checks/min")
    print(f"{Style.RESET_ALL}{Fore.CYAN}    {'elapsed':<14}{Style.BRIGHT}{elapsed_s}")
    if rotator:
        s = rotator.stats()
        print(f"{Style.RESET_ALL}{Fore.CYAN}    {'proxies':<14}{Style.BRIGHT}{s['active']}/{s['total']}{Style.RESET_ALL}{Fore.MAGENTA + Style.DIM} alive")
    print(f"{Style.RESET_ALL}{Fore.MAGENTA}    {'─' * w}\n")

def load_userfile(path):
    if not os.path.exists(path):
        print(f"{Fore.RED}    [!] '{path}' not found."); return None
    with open(path) as f:
        users = [l.strip() for l in f if l.strip()]
    if not users:
        print(f"{Fore.YELLOW}    [!] File is empty."); return None
    return users

# ══════════════════════════════════════════════════════════════
# WEBHOOK
# ══════════════════════════════════════════════════════════════
_PURL = {"Instagram":"https://www.instagram.com/{}/",
         "TikTok":   "https://www.tiktok.com/@{}",
         "Discord":  "https://discord.com/users/{}"}

def send_webhook(platform, username):
    if not WEBHOOK_URL or WEBHOOK_URL == "YOUR_DISCORD_WEBHOOK_URL_HERE": return
    payload = {
        "username": "LAKE NOTIFIER",
        "embeds": [{"title": f" {platform} Username Available!",
                    "description": f"**@{username}** is available on {platform}!",
                    "url": _PURL.get(platform,"").format(username),
                    "color": 0x00FFB3,
                    "footer": {"text": f"LAKE • {platform} Checker"},
                    "timestamp": datetime.utcnow().isoformat()}],
        "content": f" **@{username}** is available on {platform}!",
    }
    try:
        r = requests.post(WEBHOOK_URL, json=payload, timeout=5)
        if r.status_code == 204:
            print(f"{Fore.CYAN}        >> Webhook → @{username}")
    except Exception as e:
        print(f"{Fore.RED}        x Webhook error: {e}")

# ══════════════════════════════════════════════════════════════
# PROXY ROTATOR
# ══════════════════════════════════════════════════════════════
class ProxyRotator:
    def __init__(self, path=None, max_fail=3, cooldown=60):
        self.proxies=[]; self.pool={}; self._iter=None
        self.max_fail=max_fail; self.cooldown=cooldown; self.bad=set()
        if path: self._load(path)

    def _load(self, path):
        try:
            with open(path) as f:
                lines=[l.strip() for l in f if l.strip()]
            from itertools import cycle as ic
            for p in lines:
                self.proxies.append(p)
                self.pool[p]={"fail":0,"last_fail":0,"wins":0,"active":True}
            if self.proxies:
                self._iter=ic(self.proxies[:])
                print(f"{Fore.GREEN}    [v] Loaded {len(self.proxies)} proxies")
            else:
                print(f"{Fore.YELLOW}    [!] No proxies in {path}")
        except FileNotFoundError:
            print(f"{Fore.RED}    [!] '{path}' not found — running direct")

    def next(self):
        if not self.proxies: return None
        for _ in range(len(self.proxies)):
            p=next(self._iter)
            if p not in self.bad and self.pool[p]["active"]: return p
        self._revive(); return None

    def best(self):
        a=[p for p in self.proxies if p not in self.bad]
        return max(a,key=lambda p:self.pool[p]["wins"],default=None)

    def rand(self):
        a=[p for p in self.proxies if p not in self.bad]
        return random.choice(a) if a else None

    def pick(self, mode):
        if not self.proxies: return None
        return self.best() if mode=="2" else self.rand() if mode=="3" else self.next()

    def ok(self, p):
        if p not in self.pool: return
        self.pool[p]["wins"]+=1; self.pool[p]["fail"]=0
        self.bad.discard(p); self.pool[p]["active"]=True

    def fail(self, p):
        if p not in self.pool: return
        self.pool[p]["fail"]+=1; self.pool[p]["last_fail"]=time.time()
        if self.pool[p]["fail"]>=self.max_fail:
            self.bad.add(p); self.pool[p]["active"]=False
            print(f"{Fore.YELLOW}        [!]  Dead: {p[:50]}")

    def _revive(self):
        now=time.time(); n=0
        for p in list(self.bad):
            if now-self.pool[p]["last_fail"]>=self.cooldown:
                self.bad.discard(p); self.pool[p].update(active=True,fail=0); n+=1
        if n: print(f"{Fore.GREEN}    [v] Revived {n} proxies")

    def _load_single(self, raw):
        from itertools import cycle as ic
        p=raw.strip()
        self.proxies.append(p)
        self.pool[p]={"fail":0,"last_fail":0,"wins":0,"active":True}
        self._iter=ic(self.proxies[:])
        print(f"{Fore.GREEN}    [v] Using single proxy: {p[:60]}")

    def as_dict(self, p):
        if not p: return None
        if not p.startswith("http"): p="http://"+p
        return {"http":p,"https":p}

    def stats(self):
        return {"total":len(self.proxies),"active":len(self.proxies)-len(self.bad),"dead":len(self.bad)}


def setup_proxies(label=""):
    if not yn(f"Use proxies{' for '+label if label else ''}?"):
        return None, None
    section("PROXY SOURCE")
    opt("1","File",         f"load from {PROXY_FILE}")
    opt("2","Single proxy", "paste one proxy to rotate on")
    src=ask("Source (1/2) [default 1]: ").strip() or "1"

    rotator=ProxyRotator(max_fail=3,cooldown=45)
    if src=="2":
        raw=ask("Proxy (host:port or http://host:port): ").strip()
        if not raw:
            print(f"{Fore.YELLOW}    [!] Nothing entered — running direct.")
            return None, None
        rotator._load_single(raw)
    else:
        rotator._load(PROXY_FILE)

    if not rotator.proxies:
        print(f"{Fore.YELLOW}    [!] No proxies — running direct.")
        return None, None

    if len(rotator.proxies)==1:
        return rotator, "1"

    section("PROXY MODE")
    opt("1","Sequential","cycle in order")
    opt("2","Best",      "highest win-rate")
    opt("3","Random",    "random each request")
    mode=ask("Mode (1/2/3) [default 1]: ").strip() or "1"
    return rotator, mode

# ══════════════════════════════════════════════════════════════
# MODULE 1 — USERNAME GENERATOR
# ══════════════════════════════════════════════════════════════

# ── Built-in curated wordlist ─────────────────────────────────
_BUILTIN = (
    "storm","frost","flame","blaze","shadow","nova","void","echo","mist","dawn",
    "dusk","rain","ash","tide","peak","gale","ember","clay","reed","crest",
    "red","blue","gold","silver","grey","teal","jade","onyx","ruby","amber",
    "ivory","coral","rose","sage","slate","steel","cobalt","indigo","scarlet",
    "wolf","bear","fox","hawk","lion","viper","raven","cobra","elk","lynx",
    "crane","finch","bison","kite","heron","mink","puma","wren","osprey",
    "pixel","blade","ghost","apex","nexus","orbit","pulse","surge","flux","grid",
    "arc","byte","core","dart","edge","forge","haze","iris","knot","lure",
    "maze","node","plex","rift","span","sync","trek","vale","ward","zone",
    "ace","aid","aim","axe","bay","bit","bow","box","bud","bug",
    "cap","cod","cut","den","dew","dim","dot","dub","dye","eel",
    "ego","elf","elm","eve","fan","fig","fin","fog","fur","gap",
    "gel","gem","gin","gnu","gum","guy","ham","hay","hen","hip",
    "hog","hub","hug","hum","ice","imp","ink","ion","ivy","jam",
    "jar","jaw","jet","jig","joy","jug","keg","key","kid","kin",
    "kit","lag","lap","law","lay","leg","lid","lip","log","lug",
    "mad","map","mat","mob","mod","mop","mud","mug","nap","net",
    "nip","nod","nut","oak","oar","oat","odd","ode","oil","ore",
    "orb","pad","pan","paw","peg","pen","pet","pie","pig","pin",
    "pit","pod","pot","pro","pub","pun","pup","put","rag","ram",
    "rap","raw","ray","rep","rid","rig","rip","rod","rot","row",
    "rub","rue","rug","rum","rut","rye","sac","sag","sap","saw",
    "sea","set","sin","sip","ski","sky","sob","son","spa","spy",
    "sub","sue","sum","sup","tab","tan","tap","tar","ten","tie",
    "tin","tip","toe","top","toy","tub","tug","urn","van","vat",
    "vim","vow","wag","war","wax","web","wed","wig","wit","woe",
    "yam","yap","yen","yew","zen","zig","zap",
)

def _load_words():
    for fname in ("words.txt","wordlist.txt","words_alpha.txt"):
        if os.path.exists(fname):
            try:
                with open(fname,encoding="utf-8",errors="ignore") as f:
                    w=[l.strip().lower() for l in f if 3<=len(l.strip())<=9 and l.strip().isalpha()]
                if len(w)>500:
                    print(f"{Fore.GREEN}    [v] Loaded {len(w):,} words from {fname}")
                    return w
            except: pass
    for url in [
        "https://raw.githubusercontent.com/dwyl/english-words/master/words_alpha.txt",
        "https://raw.githubusercontent.com/first20hours/google-10000-english/master/google-10000-english-no-swears.txt",
    ]:
        try:
            r=requests.get(url,timeout=7)
            if r.status_code==200:
                w=[l.strip().lower() for l in r.text.splitlines() if 3<=len(l.strip())<=9 and l.strip().isalpha()]
                if len(w)>500:
                    print(f"{Fore.GREEN}    [v] Loaded {len(w):,} words from web")
                    return w
        except: pass
    print(f"{Fore.YELLOW}    [!] Using built-in wordlist ({len(_BUILTIN)} words)")
    return list(_BUILTIN)

WORDS=_load_words()

# ── Placement engine ──────────────────────────────────────────
VOWELS_SET=set("aeiou")
PAIRS=["th","he","in","er","an","re","on","at","en","nd","st","es","al","or"]
CONS_STR="".join(sorted(set(string.ascii_lowercase)-VOWELS_SET))

def _ask_placement(char_name):
    section(f"{char_name.upper()} PLACEMENT")
    opt("1","Random",             "anywhere in the name")
    opt("2","Always at start",    "very first character")
    opt("3","Always at end",      "very last character")
    opt("4","Middle only",        "never first or last position")
    opt("5","After first vowel cluster",  "natural word split")
    opt("6","Before last vowel cluster",  "near the end")
    c=ask(f"Place {char_name} (1–6) [default 1]: ").strip() or "1"
    return c if c in "123456" else "1"

def _insert(s, ch, pl):
    if not ch or not s: return s
    n=len(s)
    if pl=="2": return ch+s
    if pl=="3": return s+ch
    if pl=="4":
        if n<2: return s+ch
        return s[:random.randint(1,n-1)]+ch+s[random.randint(1,n-1):]
    if pl=="5":
        idx=1
        for k in range(1,n):
            if (s[k-1] in VOWELS_SET)!=(s[k] in VOWELS_SET): idx=k; break
        return s[:idx]+ch+s[idx:]
    if pl=="6":
        idx=n-1
        for k in range(n-2,0,-1):
            if (s[k] in VOWELS_SET)!=(s[k+1] in VOWELS_SET): idx=k+1; break
        return s[:idx]+ch+s[idx:]
    i=random.randint(0,n)
    return s[:i]+ch+s[i:]

def _trim_pad(name, length, pad_chars):
    if len(name)>length:
        lst=list(name)
        while len(lst)>length: lst.pop(len(lst)//2)
        return "".join(lst)
    while len(name)<length:
        name+=random.choice(pad_chars)
    return name

def _clean(name):
    return (bool(name) and
            not any(x in name for x in ["__","..","_.","._"]) and
            not name[0] in "._" and not name[-1] in "._")

def _apply_specials(base, specials):
    """specials = list of (char, placement, enabled)"""
    for ch,pl,en in specials:
        if en: base=_insert(base,ch,pl)
    return base

def _gen_random(length, specials, fill):
    base="".join(random.choice(string.ascii_lowercase) for _ in range(length))
    base=_apply_specials(base,specials)
    return _trim_pad(base,length,fill)

def _gen_wordlist(length, specials, fill):
    word=random.choice(WORDS)
    # optionally combine two short words
    if len(word)<length-2 and random.random()>0.5:
        word2=random.choice(WORDS)
        word=word+word2
    base=_apply_specials(word,specials)
    if random.random()>0.6:  # extra flavour
        for ch,pl,en in specials:
            if en and random.random()>0.6: base=_insert(base,ch,pl)
    return _trim_pad(base,length,fill)

def _gen_ai(length, specials, fill):
    target=max(length-sum(1 for _,_,e in specials if e),3)
    w=random.choice(string.ascii_lowercase)
    while len(w)<target:
        w+=(random.choice(PAIRS) if random.random()>.5
            else random.choice("aeiou" if w[-1] not in VOWELS_SET else CONS_STR))
    base=_apply_specials(w,specials)
    return _trim_pad(base,length,fill)

_spin_flag=False
def _spinner():
    fr="⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"; i=0
    while _spin_flag:
        print(Fore.MAGENTA+f"\r    {fr[i%len(fr)]} Generating...",end="",flush=True)
        time.sleep(0.07); i+=1
    print("\r"+" "*35+"\r",end="",flush=True)

def _next_file(prefix):
    i=1
    while True:
        n=f"{prefix}{i}.txt"
        if not os.path.exists(n): return n
        i+=1

def run_generator(mode_char):
    global _spin_flag
    names={"A":"Random","B":"Wordlist Semi-OG","C":"AI Word"}
    clear(); banner(); section(names[mode_char]+" Generator")
    try:
        amount=int(ask("Amount to generate: "))
        length=int(ask("Exact character length: "))
        if amount<1 or length<1: raise ValueError
    except ValueError:
        print(Fore.RED+"\n    [!] Enter valid positive numbers."); time.sleep(1.5); return

    section("SPECIAL CHARACTERS")
    u_num=yn("Include numbers?    ")
    num_pl=_ask_placement("numbers") if u_num else "1"
    u_und=yn("Include underscores?")
    und_pl=_ask_placement("underscore") if u_und else "1"
    u_dot=yn("Include dots?       ")
    dot_pl=_ask_placement("dot") if u_dot else "1"

    section("EXTRA OPTIONS")
    force_all  = yn("Force ALL enabled specials in every name?")
    no_consec  = yn("Reject consecutive specials (e.g. a__b)?  [recommended]")
    allow_lead = not yn("Reject names that start/end with a special char? [recommended]")

    fill=string.ascii_lowercase+(string.digits if u_num else "")

    _spin_flag=True
    t=threading.Thread(target=_spinner,daemon=True); t.start()

    results=[]; attempts=0
    while len(results)<amount and attempts<amount*500:
        attempts+=1
        d=random.choice(string.digits)
        specials=[(d,num_pl,u_num),("_",und_pl,u_und),(".",dot_pl,u_dot)]

        if   mode_char=="A": name=_gen_random(length,specials,fill)
        elif mode_char=="B": name=_gen_wordlist(length,specials,fill)
        else:                name=_gen_ai(length,specials,fill)

        if force_all:
            for ch,pl,en in specials:
                if en and ch not in name:
                    name=_insert(name,ch,pl)
            name=_trim_pad(name,length,fill)

        if len(name)!=length: continue
        if no_consec and not _clean(name): continue
        if not allow_lead and name and name[0] in "._0123456789": continue
        if name not in results: results.append(name)

    _spin_flag=False; t.join()
    clear(); banner()
    if len(results)<amount:
        print(f"{Fore.YELLOW}    [!]  Generated {len(results)}/{amount} (constraints too tight?)\n")
    else:
        print(f"\n{Fore.GREEN}    v {len(results)} usernames generated\n")
    for i,n in enumerate(results[:20],1):
        print(f"{Fore.MAGENTA}    ({i:02}) {Fore.WHITE}{n}")
    if len(results)>20: print(f"{Fore.MAGENTA}    ... and {len(results)-20} more")
    fname=_next_file("usergen")
    with open(fname,"w",encoding="utf-8") as f: f.write("\n".join(results))
    print(f"\n{Fore.CYAN}    Saved → {Fore.WHITE}{fname}")
    ask("Press Enter to return...")

# ══════════════════════════════════════════════════════════════
# MODULE 2 — INSTAGRAM CHECKER
# ══════════════════════════════════════════════════════════════
# Endpoint: i.instagram.com/api/v1/users/check_username/
# Requires: sessionid cookie (no false positives, binary response)
# Response: {"available": true/false, "username": "..."}
# ══════════════════════════════════════════════════════════════

_IG_DEAD = threading.Event()   # set when session is confirmed dead

def _ig_headers(sid, csrftoken="missing"):
    """Build mobile API headers. Uses Android app ID for stable auth."""
    return {
        "User-Agent":            "Instagram 275.0.0.27.98 Android (33/13; 420dpi; 1080x2400; samsung; SM-G991B; o1s; exynos2100; en_US; 458229258)",
        "Accept":                "*/*",
        "Accept-Language":       "en-US",
        "Accept-Encoding":       "gzip, deflate",
        "Content-Type":          "application/x-www-form-urlencoded; charset=UTF-8",
        "X-IG-App-ID":           "936619743392459",
        "X-IG-Capabilities":     "3brTvw==",
        "X-IG-Connection-Type":  "WIFI",
        "X-IG-Connection-Speed": f"{random.randint(1000,9000)}kbps",
        "X-IG-Bandwidth-Speed-KBPS":   str(random.randint(5000,20000)),
        "X-IG-Bandwidth-TotalBytes-B": str(random.randint(500000,5000000)),
        "X-CSRFToken":           csrftoken,
        "Cookie":                f"sessionid={sid}; csrftoken={csrftoken};",
    }

async def _ig_one(session, user, sem, sid, pd):
    if _IG_DEAD.is_set():
        return user, "SESSION_DEAD"
    async with sem:
        await asyncio.sleep(random.uniform(0.5, 1.5))
        kw = {"timeout": 15}
        if pd: kw["proxies"] = pd
        csrf = "".join(random.choices(string.ascii_letters + string.digits, k=32))
        hdrs = _ig_headers(sid, csrf)
        try:
            r = await session.post(
                "https://i.instagram.com/api/v1/users/check_username/",
                headers=hdrs,
                data={"username": user},
                impersonate="chrome124",
                **kw,
            )
            if r.status_code == 200:
                body = r.json()
                avail = body.get("available")
                if avail is True:  return user, "AVAILABLE"
                if avail is False: return user, "TAKEN"
                # Unexpected shape — log and treat as error
                return user, f"PARSE_ERR"
            if r.status_code == 400:
                # 400 with "username" error key = taken or format invalid
                try:
                    errs = r.json().get("errors", {})
                    if "username" in errs:
                        msgs = str(errs["username"]).lower()
                        if "taken" in msgs or "unavailable" in msgs:
                            return user, "TAKEN"
                        return user, "INVALID"
                except: pass
                return user, "TAKEN"  # safe default on 400
            if r.status_code == 429:
                return user, "RATE_LIMIT"
            if r.status_code in (401, 403):
                _IG_DEAD.set()
                return user, "SESSION_DEAD"
            return user, f"HTTP_{r.status_code}"
        except Exception as e:
            s = str(e).lower()
            if "timeout"  in s: return user, "TIMEOUT"
            if "proxy"    in s: return user, "PROXY_ERR"
            return user, "CONN_ERR"

async def _ig_run(users, sid, rotator, mode, conc, sfile):
    _IG_DEAD.clear()
    sem   = asyncio.Semaphore(conc)
    stats = {"checked":0,"available":0,"taken":0,"errors":0}
    total = len(users); done = 0
    async with AsyncSession() as session:
        proxy_map = {}; futures = []
        for u in users:
            px = rotator.pick(mode) if rotator else None
            pd = rotator.as_dict(px) if rotator and px else None
            fut = asyncio.ensure_future(_ig_one(session, u, sem, sid, pd))
            proxy_map[fut] = px; futures.append(fut)
        for fut in asyncio.as_completed(futures):
            done += 1
            px = proxy_map.get(fut)
            try:
                user, status = await fut
            except Exception:
                stats["errors"] += 1; continue
            stats["checked"] += 1
            print_result(done, total, user, status)
            if rotator and px:
                bad = status in ("RATE_LIMIT","TIMEOUT","CONN_ERR","PROXY_ERR","SESSION_DEAD")
                (rotator.fail if bad else rotator.ok)(px)
            if status == "AVAILABLE":
                with open(sfile, "a") as f: f.write(user + "\n")
                send_webhook("Instagram", user); stats["available"] += 1
            elif status == "TAKEN":   stats["taken"]  += 1
            elif status == "SESSION_DEAD":
                stats["errors"] += 1
                print(f"\n{Fore.RED}    [!] session dead — halting Instagram checker")
                for pending in futures:
                    if not pending.done(): pending.cancel()
                break
            else: stats["errors"] += 1
    return stats

def run_instagram_checker():
    if not CFFI_OK:
        print(f"{Fore.RED}    [!] curl_cffi required.  pip install curl_cffi")
        ask("Press Enter..."); return
    clear(); banner(); section("INSTAGRAM CHECKER")

    ufile = ask(f"Usernames file  [{IG_USER_FILE}]: ").strip() or IG_USER_FILE
    sfile = ask(f"Save results to [{IG_SAVE_FILE}]: ").strip() or IG_SAVE_FILE

    sid = INSTAGRAM_SESSION
    _placeholder = not sid or sid == "YOUR_INSTAGRAM_SESSION_ID_HERE"
    if _placeholder:
        print(f"\n{Fore.YELLOW}    sessionid required for accurate checking.")
        print(f"{Fore.MAGENTA + Style.DIM}    DevTools → Application → Cookies → instagram.com → sessionid")
        inp = ask("sessionid: ").strip()
        if not inp:
            print(f"{Fore.RED}    [!] no sessionid — cannot check accurately. aborting.")
            ask("Press Enter..."); return
        sid = inp
    else:
        print(f"\n{Fore.GREEN}    [v] sessionid loaded from config")
        if ask("Use saved sessionid? (y/n): ").strip().lower() == "n":
            inp = ask("sessionid: ").strip()
            sid = inp if inp else sid

    users = load_userfile(ufile)
    if not users: ask("Press Enter..."); return

    try: conc = int(ask("Concurrent checks [5]: ").strip() or "5")
    except: conc = 5

    rotator, mode = setup_proxies("Instagram")
    print(f"\n{Fore.CYAN}    checking {len(users)} usernames  ×{conc}\n")
    start = time.time()
    try:
        stats = asyncio.run(_ig_run(users, sid, rotator, mode, conc, sfile))
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}    [!] stopped.")
        stats = {}
    print_final(stats, time.time() - start, rotator)
    ask("\nPress Enter to return...")

# ══════════════════════════════════════════════════════════════
# MODULE 3 — TIKTOK CHECKER
# ══════════════════════════════════════════════════════════════
# Primary:  GET /api/user/detail/?uniqueId=USER  (internal JSON API)
#           statusCode=0 + user object = TAKEN
#           statusCode=10202 or empty user = AVAILABLE
# Fallback: HEAD /@USER  — 404=available, 200=taken
# ══════════════════════════════════════════════════════════════

_TT_WEB_HDR = {
    "User-Agent":      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept":          "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Referer":         "https://www.tiktok.com/",
    "Sec-Fetch-Dest":  "empty",
    "Sec-Fetch-Mode":  "cors",
    "Sec-Fetch-Site":  "same-origin",
}

_TT_PAGE_HDR = {
    "User-Agent":      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Accept":          "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Sec-Fetch-Mode":  "navigate",
    "Sec-Fetch-Dest":  "document",
}

_tt_stop = threading.Event()

async def _tt_one(session, user, sem, pd):
    if _tt_stop.is_set():
        return user, "STOPPED"
    async with sem:
        await asyncio.sleep(random.uniform(0.3, 1.0))
        kw = {"timeout": 15}
        if pd: kw["proxies"] = pd

        # ── Primary: internal user detail API ──────────────────────────
        # TikTok's own web player calls this endpoint; returns clean JSON.
        try:
            params = {
                "uniqueId": user,
                "msToken":  "",
                "aid":      "1988",
            }
            r = await session.get(
                "https://www.tiktok.com/api/user/detail/",
                headers=_TT_WEB_HDR,
                params=params,
                impersonate="chrome124",
                **kw,
            )
            if r.status_code == 200:
                try:
                    data = r.json()
                    sc   = data.get("statusCode", -1)
                    user_obj = data.get("userInfo", {}).get("user", {})
                    if sc == 0 and user_obj.get("uniqueId"):
                        return user, "TAKEN"
                    if sc in (10202, 10221):   # user not found / deactivated
                        return user, "AVAILABLE"
                    if sc == 0 and not user_obj:
                        return user, "AVAILABLE"
                    # Non-zero unknown code — fall through
                except: pass
            if r.status_code == 429:
                return user, "RATE_LIMIT"
        except Exception as e:
            s = str(e).lower()
            if "timeout" in s: return user, "TIMEOUT"
            if "proxy"   in s: return user, "PROXY_ERR"
            # connection error — fall through to page check

        # ── Fallback: profile page HEAD request ────────────────────────
        try:
            r2 = await session.head(
                f"https://www.tiktok.com/@{user}",
                headers=_TT_PAGE_HDR,
                impersonate="chrome124",
                allow_redirects=True,
                **kw,
            )
            if r2.status_code == 404:
                return user, "AVAILABLE"
            if r2.status_code == 200:
                return user, "TAKEN"
            if r2.status_code == 429:
                return user, "RATE_LIMIT"
            return user, f"HTTP_{r2.status_code}"
        except Exception as e:
            s = str(e).lower()
            if "timeout" in s: return user, "TIMEOUT"
            if "proxy"   in s: return user, "PROXY_ERR"
            return user, "CONN_ERR"

async def _tt_run(users, rotator, mode, conc, sfile):
    sem   = asyncio.Semaphore(conc)
    stats = {"checked":0,"available":0,"taken":0,"errors":0}
    total = len(users); done = 0
    async with AsyncSession() as session:
        proxy_map = {}; futures = []
        for u in users:
            if _tt_stop.is_set(): break
            px = rotator.pick(mode) if rotator else None
            pd = rotator.as_dict(px) if rotator and px else None
            fut = asyncio.ensure_future(_tt_one(session, u, sem, pd))
            proxy_map[fut] = px; futures.append(fut)
        for fut in asyncio.as_completed(futures):
            if _tt_stop.is_set(): fut.cancel(); continue
            done += 1
            px = proxy_map.get(fut)
            try:
                user, status = await fut
            except Exception:
                stats["errors"] += 1; continue
            stats["checked"] += 1
            print_result(done, total, user, status)
            if rotator and px:
                bad = status in ("RATE_LIMIT","TIMEOUT","CONN_ERR","PROXY_ERR")
                (rotator.fail if bad else rotator.ok)(px)
            if status == "AVAILABLE":
                with open(sfile, "a") as f: f.write(user + "\n")
                send_webhook("TikTok", user); stats["available"] += 1
            elif status == "TAKEN":  stats["taken"]  += 1
            else:                    stats["errors"]  += 1
    return stats

def run_tiktok_checker():
    if not CFFI_OK:
        print(f"{Fore.RED}    [!] curl_cffi required.  pip install curl_cffi")
        ask("Press Enter..."); return
    clear(); banner(); section("TIKTOK CHECKER")

    ufile = ask(f"Usernames file  [{TT_USER_FILE}]: ").strip() or TT_USER_FILE
    sfile = ask(f"Save results to [{TT_SAVE_FILE}]: ").strip() or TT_SAVE_FILE
    users = load_userfile(ufile)
    if not users: ask("Press Enter..."); return

    try: conc = int(ask("Concurrent checks [8]: ").strip() or "8")
    except: conc = 8

    rotator, mode = setup_proxies("TikTok")
    print(f"\n{Fore.CYAN}    checking {len(users)} usernames  ×{conc}\n")
    _tt_stop.clear()
    start = time.time()
    try:
        stats = asyncio.run(_tt_run(users, rotator, mode, conc, sfile))
    except KeyboardInterrupt:
        _tt_stop.set()
        print(f"\n{Fore.YELLOW}    [!] stopped.")
        stats = {}
    print_final(stats, time.time() - start, rotator)
    ask("\nPress Enter to return...")

# ══════════════════════════════════════════════════════════════
# MODULE 4 — DISCORD CHECKER
# ══════════════════════════════════════════════════════════════
# WITH token:    POST /api/v9/users/@me/pomelo-attempt → {"taken": bool}
# WITHOUT token: POST /api/v9/unique-username/username-attempt-unauthed-reg
#                → {"taken": bool}  (same shape, no auth needed)
# Fallback:      register probe — parse _errors array properly
# ══════════════════════════════════════════════════════════════

import base64 as _b64

def _dc_superprops():
    """Generate X-Super-Properties with current build number."""
    import json as _json
    props = {
        "os": "Windows", "browser": "Chrome", "device": "",
        "system_locale": "en-US",
        "browser_user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "browser_version": "125.0.0.0", "os_version": "10",
        "release_channel": "stable", "client_build_number": 311810,
    }
    return _b64.b64encode(_json.dumps(props, separators=(",",":")).encode()).decode()

_DC_BASE_HDR = {
    "Content-Type":       "application/json",
    "Accept":             "*/*",
    "Accept-Language":    "en-US,en;q=0.9",
    "Origin":             "https://discord.com",
    "Referer":            "https://discord.com/register",
    "User-Agent":         "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "X-Discord-Locale":   "en-US",
    "X-Discord-Timezone": "America/New_York",
    "X-Super-Properties": _dc_superprops(),
}

def _dc_parse_errors(body: dict) -> str:
    """Walk Discord's nested _errors structure and return status string."""
    errs = body.get("errors", {})
    username_errs = errs.get("username", {})
    msgs = []
    # Discord wraps errors as {"_errors": [{"code":"...", "message":"..."}]}
    if isinstance(username_errs, dict):
        for v in username_errs.values():
            if isinstance(v, list):
                for item in v:
                    if isinstance(item, dict):
                        msgs.append(item.get("message","").lower())
            elif isinstance(v, str):
                msgs.append(v.lower())
    elif isinstance(username_errs, list):
        for item in username_errs:
            if isinstance(item, dict): msgs.append(item.get("message","").lower())
            elif isinstance(item, str): msgs.append(item.lower())

    if any("taken" in m or "unavailable" in m or "already" in m for m in msgs):
        return "TAKEN"
    if msgs:
        return "INVALID"   # username errors but not "taken"
    # No username errors in the 400 — check what other errors exist
    if "email" in errs and "username" not in errs:
        return "AVAILABLE"  # only email errors = username itself was fine
    if body.get("captcha_key"):
        return "CAPTCHA"
    return "UNKNOWN"

_dc_stop = threading.Event()

async def _dc_one(session, user, sem, pd, token):
    if _dc_stop.is_set():
        return user, "STOPPED"
    async with sem:
        await asyncio.sleep(random.uniform(0.2, 0.8))
        def _kw(extra=None):
            h = dict(_DC_BASE_HDR)
            if extra: h.update(extra)
            k = {"headers": h, "impersonate": "chrome124", "timeout": 15}
            if pd: k["proxies"] = pd
            return k

        # ── Method A: token pomelo (most accurate) ─────────────────────
        if token:
            try:
                r = await session.post(
                    "https://discord.com/api/v9/users/@me/pomelo-attempt",
                    json={"username": user},
                    **_kw({"Authorization": token}),
                )
                if r.status_code == 200:
                    taken = r.json().get("taken")
                    if taken is True:  return user, "TAKEN"
                    if taken is False: return user, "AVAILABLE"
                if r.status_code == 401:
                    token = None   # invalidate, fall through
                if r.status_code == 429:
                    return user, "RATE_LIMIT"
            except Exception as e:
                s = str(e).lower()
                if "timeout" in s: return user, "TIMEOUT"
                if "proxy"   in s: return user, "PROXY_ERR"

        # ── Method B: unauthed pomelo ──────────────────────────────────
        try:
            r = await session.post(
                "https://discord.com/api/v9/unique-username/username-attempt-unauthed-reg",
                json={"username": user},
                **_kw(),
            )
            if r.status_code == 200:
                taken = r.json().get("taken")
                if taken is True:  return user, "TAKEN"
                if taken is False: return user, "AVAILABLE"
            if r.status_code == 429:
                return user, "RATE_LIMIT"
        except Exception as e:
            s = str(e).lower()
            if "timeout" in s: return user, "TIMEOUT"
            if "proxy"   in s: return user, "PROXY_ERR"

        # ── Method C: register probe — careful error parsing ───────────
        try:
            payload = {
                "username":      user,
                "email":         f"lk{''.join(random.choices(string.digits, k=9))}@proton.me",
                "password":      "Lk!" + "".join(random.choices(string.ascii_letters + string.digits, k=14)),
                "date_of_birth": f"{random.randint(1990,2000)}-{random.randint(1,12):02d}-{random.randint(1,28):02d}",
                "consent":       True,
            }
            r = await session.post(
                "https://discord.com/api/v9/auth/register",
                json=payload,
                **_kw(),
            )
            if r.status_code == 200:
                # Successfully registered — was available
                return user, "AVAILABLE"
            if r.status_code == 429:
                return user, "RATE_LIMIT"
            if r.status_code == 400:
                try: body = r.json()
                except: return user, "CONN_ERR"
                result = _dc_parse_errors(body)
                if result == "CAPTCHA":
                    # Captcha = IP flagged; rotate proxy, retry once
                    return user, "RATE_LIMIT"
                if result == "UNKNOWN":
                    # 400 with no recognisable error shape — don't guess
                    return user, f"HTTP_400"
                return user, result
            return user, f"HTTP_{r.status_code}"
        except Exception as e:
            s = str(e).lower()
            if "timeout" in s: return user, "TIMEOUT"
            if "proxy"   in s: return user, "PROXY_ERR"
            return user, "CONN_ERR"

async def _dc_run(users, rotator, mode, conc, sfile, token):
    sem   = asyncio.Semaphore(conc)
    stats = {"checked":0,"available":0,"taken":0,"errors":0,"rl":0}
    total = len(users); done = 0
    async with AsyncSession() as session:
        proxy_map = {}; futures = []
        for u in users:
            if _dc_stop.is_set(): break
            px = rotator.pick(mode) if rotator else None
            pd = rotator.as_dict(px) if rotator and px else None
            fut = asyncio.ensure_future(_dc_one(session, u, sem, pd, token))
            proxy_map[fut] = px; futures.append(fut)
        for fut in asyncio.as_completed(futures):
            if _dc_stop.is_set(): fut.cancel(); continue
            done += 1
            px = proxy_map.get(fut)
            try:
                user, status = await fut
            except Exception:
                stats["errors"] += 1; continue
            stats["checked"] += 1
            print_result(done, total, user, status)
            if rotator and px:
                bad = status in ("RATE_LIMIT","TIMEOUT","CONN_ERR","PROXY_ERR")
                (rotator.fail if bad else rotator.ok)(px)
            if status == "AVAILABLE":
                with open(sfile,"a") as f: f.write(user + "\n")
                send_webhook("Discord", user); stats["available"] += 1
            elif status == "TAKEN":       stats["taken"]  += 1
            elif status == "RATE_LIMIT":  stats["rl"] += 1; stats["errors"] += 1
            else:                         stats["errors"]  += 1
    if stats["rl"]:
        print(f"{Fore.YELLOW}\n    [!] {stats['rl']} rate limits — lower concurrency or rotate proxies faster")
    return stats

def run_discord_checker():
    if not CFFI_OK:
        print(f"{Fore.RED}    [!] curl_cffi required.  pip install curl_cffi")
        ask("Press Enter..."); return
    clear(); banner(); section("DISCORD CHECKER")

    ufile = ask(f"Usernames file  [{DC_USER_FILE}]: ").strip() or DC_USER_FILE
    sfile = ask(f"Save results to [{DC_SAVE_FILE}]: ").strip() or DC_SAVE_FILE
    users = load_userfile(ufile)
    if not users: ask("Press Enter..."); return

    token = DISCORD_TOKEN
    _placeholder = not token or token == "YOUR_DISCORD_TOKEN_HERE"
    if _placeholder:
        print(f"\n{Fore.MAGENTA + Style.DIM}    token optional — unauthed pomelo used if skipped")
        print(f"{Fore.MAGENTA + Style.DIM}    DevTools → Network → any discord request → Authorization header")
        inp = ask("Token (Enter to skip): ").strip()
        token = inp if inp else None
    else:
        print(f"\n{Fore.GREEN}    [v] token loaded from config")
        if ask("Use saved token? (y/n): ").strip().lower() == "n":
            token = None

    try: conc = int(ask("Concurrent checks [5]: ").strip() or "5")
    except: conc = 5

    rotator, mode = setup_proxies("Discord")
    method = "token pomelo" if token else "unauthed pomelo"
    print(f"\n{Fore.CYAN}    method  {method}")
    print(f"{Fore.CYAN}    checking {len(users)} usernames  ×{conc}\n")

    _dc_stop.clear()
    start = time.time()
    try:
        stats = asyncio.run(_dc_run(users, rotator, mode, conc, sfile, token))
    except KeyboardInterrupt:
        _dc_stop.set()
        print(f"\n{Fore.YELLOW}    [!] stopped.")
        stats = {}
    print_final(stats, time.time() - start, rotator)
    ask("\nPress Enter to return...")

# ══════════════════════════════════════════════════════════════
# MAIN MENU
# ══════════════════════════════════════════════════════════════

# ASCII logo — drawn once, fades in on boot
_LOGO = [
    f"{Fore.MAGENTA + Style.BRIGHT}    +{'=' * 50}+",
    f"{Fore.MAGENTA + Style.BRIGHT}    |{Fore.CYAN + Style.BRIGHT}{'  ██╗      █████╗ ██╗  ██╗███████╗  ':^50}{Fore.MAGENTA + Style.BRIGHT}|",
    f"{Fore.MAGENTA + Style.BRIGHT}    |{Fore.CYAN + Style.BRIGHT}{'  ██║     ██╔══██╗██║ ██╔╝██╔════╝  ':^50}{Fore.MAGENTA + Style.BRIGHT}|",
    f"{Fore.MAGENTA + Style.BRIGHT}    |{Fore.CYAN + Style.BRIGHT}{'  ██║     ███████║█████╔╝ █████╗    ':^50}{Fore.MAGENTA + Style.BRIGHT}|",
    f"{Fore.MAGENTA + Style.BRIGHT}    |{Fore.CYAN + Style.BRIGHT}{'  ██║     ██╔══██║██╔═██╗ ██╔══╝    ':^50}{Fore.MAGENTA + Style.BRIGHT}|",
    f"{Fore.MAGENTA + Style.BRIGHT}    |{Fore.CYAN + Style.BRIGHT}{'  ███████╗██║  ██║██║  ██╗███████╗  ':^50}{Fore.MAGENTA + Style.BRIGHT}|",
    f"{Fore.MAGENTA + Style.BRIGHT}    |{Fore.CYAN + Style.BRIGHT}{'  ╚══════╝╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝  ':^50}{Fore.MAGENTA + Style.BRIGHT}|",
    f"{Fore.MAGENTA + Style.BRIGHT}    |{Fore.WHITE}{'  multi-tool  ·  @jxyv':^50}{Fore.MAGENTA + Style.BRIGHT}|",
    f"{Fore.MAGENTA + Style.BRIGHT}    +{'=' * 50}+",
]

_booted = False

def _boot():
    global _booted
    if _booted: return
    _booted = True
    clear()
    steps = [
        f"{Fore.MAGENTA + Style.DIM}    initializing lake...",
        f"{Fore.CYAN}    loading modules...",
        f"{Fore.GREEN}    ready.",
    ]
    for s in steps:
        print(s, flush=True)
        time.sleep(0.35)
    time.sleep(0.1)
    clear()
    for line in _LOGO:
        print(line, flush=True)
        time.sleep(0.06)
    time.sleep(0.3)

def banner():
    for line in _LOGO:
        print(line)

def _draw_menu():
    clear()
    banner()
    print()

    # status line
    ig_pill = (f"{Fore.GREEN}※ SID{Style.RESET_ALL}"
               if (INSTAGRAM_SESSION and INSTAGRAM_SESSION != "YOUR_INSTAGRAM_SESSION_ID_HERE")
               else f"{Fore.MAGENTA + Style.DIM}unauthed{Style.RESET_ALL}")
    dc_pill = (f"{Fore.GREEN}※ TOKEN{Style.RESET_ALL}"
               if (DISCORD_TOKEN and DISCORD_TOKEN != "YOUR_DISCORD_TOKEN_HERE")
               else f"{Fore.MAGENTA + Style.DIM}unauthed{Style.RESET_ALL}")
    ck_pill = (f"{Fore.GREEN}※ WORKING{Style.RESET_ALL}"
               if CFFI_OK
               else f"{Fore.RED}disabled{Style.RESET_ALL}")

    print(f"    {Fore.MAGENTA + Style.DIM}checkers {Style.RESET_ALL}{ck_pill}    "
          f"{Fore.MAGENTA + Style.DIM}insta {Style.RESET_ALL}{ig_pill}    "
          f"{Fore.MAGENTA + Style.DIM}discord {Style.RESET_ALL}{dc_pill}")

    section("GENERATORS")
    opt("1", "Random Usernames",  "random with special char control")
    opt("2", "Wordlist Semi-OGs", "real words  ·  natural-looking")
    opt("3", "AI User Generator", "pronounceable  ·  real-like patterns")

    section("CHECKERS")
    opt("4", "Instagram",  "sessionid ·  some false-positives")
    opt("5", "TikTok",     "profile scrape   ·  proxy support")
    opt("6", "Discord",    "pomelo-attempt· token or unauthed")

    section("")
    opt("0", "Exit")
    print()

def main():
    _boot()
    while True:
        _draw_menu()
        c = ask("Select: ").strip()
        if   c == "1": run_generator("A")
        elif c == "2": run_generator("B")
        elif c == "3": run_generator("C")
        elif c == "4": run_instagram_checker()
        elif c == "5": run_tiktok_checker()
        elif c == "6": run_discord_checker()
        elif c == "0":
            clear()
            print(f"\n{Fore.MAGENTA}    goodbye. — lake\n")
            time.sleep(1.3)
            break

if __name__=="__main__":
    main()
