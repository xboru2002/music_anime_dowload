"""
Anime RED Music Downloader
===========================
pip install customtkinter yt-dlp mutagen Pillow requests
+ ffmpeg on PATH

منطق الصورة:
  - كل أغنية تحصل على thumbnail خاص بفيديوها من YouTube
  - بوستر الأنمي يُستخدم فقط للعرض في الواجهة
"""

import os, sys, time, threading, io
import requests

# ══════════════════════════════════════
#  PYINSTALLER — ffmpeg path fix
# ══════════════════════════════════════
def _base_path() -> str:
    """يرجع المجلد الذي يحتوي على ffmpeg سواء كنا في .exe أو في .py"""
    if getattr(sys, "frozen", False):
        return sys._MEIPASS          # داخل الـ exe
    return os.path.dirname(os.path.abspath(__file__))  # وقت التطوير

_FF_DIR = _base_path()
os.environ["PATH"] = _FF_DIR + os.pathsep + os.environ.get("PATH", "")
import customtkinter as ctk
import yt_dlp
from PIL import Image
from mutagen.id3 import ID3, APIC, TIT2, TPE1, TALB, error as MutagenError

# ══════════════════════════════════════
#  CONFIG & COLORS
# ══════════════════════════════════════
BG_COLOR    = "#050505"
CARD_BG     = "#0f0f0f"
ACCENT_RED  = "#ff0000"
TEXT_WHITE  = "#ffffff"
ANIMETHEMES = "https://api.animethemes.moe"


def sanitize(name: str) -> str:
    for ch in r'\/:*?"<>|':
        name = name.replace(ch, "_")
    return name.strip()


# ══════════════════════════════════════
#  POSTER PICKER — للعرض في الواجهة فقط
# ══════════════════════════════════════
def pick_poster_url(images: list) -> str:
    if not images:
        return ""
    for facet in ("poster", "large", "small"):
        for img in images:
            if img.get("facet", "").lower() == facet:
                link = img.get("link", "")
                if link:
                    return link
    for img in images:
        link = img.get("link", "")
        if link:
            return link
    return ""


# ══════════════════════════════════════
#  WAIT FOR MP3 TO FINISH WRITING
# ══════════════════════════════════════
def wait_for_file(path: str, timeout: int = 30) -> bool:
    deadline  = time.time() + timeout
    prev_size = -1
    while time.time() < deadline:
        if os.path.exists(path):
            size = os.path.getsize(path)
            if size > 0 and size == prev_size:
                return True
            prev_size = size
        time.sleep(0.5)
    return os.path.exists(path) and os.path.getsize(path) > 0


# ══════════════════════════════════════
#  EMBED COVER FROM URL
# ══════════════════════════════════════
def embed_cover_from_url(mp3_path: str, img_url: str,
                         title: str = "", artist: str = "",
                         album: str = "") -> bool:
    if not img_url:
        return False
    if not wait_for_file(mp3_path):
        return False
    try:
        resp = requests.get(img_url, timeout=15)
        resp.raise_for_status()
        buf = io.BytesIO()
        Image.open(io.BytesIO(resp.content)).convert("RGB").save(
            buf, format="JPEG", quality=90)
        jpg_bytes = buf.getvalue()

        try:
            tags = ID3(mp3_path)
        except MutagenError:
            tags = ID3()

        tags.delall("APIC")
        tags.add(APIC(encoding=3, mime="image/jpeg",
                      type=3, desc="Cover", data=jpg_bytes))
        if title:  tags.add(TIT2(encoding=3, text=title))
        if artist: tags.add(TPE1(encoding=3, text=artist))
        if album:  tags.add(TALB(encoding=3, text=album))
        tags.save(mp3_path, v2_version=3)
        return True
    except Exception as exc:
        print(f"  [embed_cover] {exc}")
        return False


# ══════════════════════════════════════
#  GUI APPLICATION
# ══════════════════════════════════════
class AnimeRedDownloader(ctk.CTk):

    def __init__(self):
        super().__init__()
        self.title("ANIME MUSIC RED")
        self.geometry("1000x850")
        self.configure(fg_color=BG_COLOR)
        self.all_songs_data: list[dict] = []
        self.image_refs:     list       = []
        self._build_ui()

    # ─────────────────────── UI ───────────────────
    def _build_ui(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=40, pady=(30, 10))
        ctk.CTkLabel(hdr, text="RED",   font=("Impact", 60),
                     text_color=ACCENT_RED).pack(side="left")
        ctk.CTkLabel(hdr, text="MUSIC", font=("Impact", 60),
                     text_color=TEXT_WHITE).pack(side="left", padx=10)

        sf = ctk.CTkFrame(self, fg_color="transparent")
        sf.pack(fill="x", padx=40, pady=10)
        self.entry = ctk.CTkEntry(
            sf, placeholder_text="Anime name (romaji – e.g. Naruto, JJK…)",
            height=55, fg_color="#111", border_color=ACCENT_RED,
            border_width=1, text_color=TEXT_WHITE, font=("Segoe UI", 16))
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.entry.bind("<Return>", lambda _: self.start_search())

        self.search_btn = ctk.CTkButton(
            sf, text="FIND SONGS", width=140, height=55,
            fg_color=ACCENT_RED, hover_color="#800000",
            font=("Arial", 14, "bold"), command=self.start_search)
        self.search_btn.pack(side="right")

        self.scroll = ctk.CTkScrollableFrame(self, fg_color=BG_COLOR, border_width=0)
        self.scroll.pack(fill="both", expand=True, padx=20, pady=10)

        ftr = ctk.CTkFrame(self, fg_color="#000", height=180)
        ftr.pack(fill="x")
        self.log_box = ctk.CTkTextbox(
            ftr, height=80, fg_color="#000",
            text_color=ACCENT_RED, font=("Consolas", 12))
        self.log_box.pack(fill="x", padx=20, pady=10)

        self.dl_btn = ctk.CTkButton(
            ftr, text="DOWNLOAD SELECTED", state="disabled",
            height=50, fg_color=ACCENT_RED, hover_color="#800000",
            font=("Arial", 18, "bold"), command=self.start_download)
        self.dl_btn.pack(pady=(0, 20))

    def _log(self, msg: str):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", f"> {msg}\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    # ─────────────────────── Search ───────────────
    def start_search(self):
        q = self.entry.get().strip()
        if not q:
            return
        self.search_btn.configure(state="disabled", text="SEARCHING…")
        for w in self.scroll.winfo_children():
            w.destroy()
        self.all_songs_data.clear()
        self.image_refs.clear()
        self.dl_btn.configure(state="disabled")
        self._log(f"Searching: {q}")
        threading.Thread(target=self._fetch, args=(q,), daemon=True).start()

    def _fetch(self, query: str):
        try:
            url  = (f"{ANIMETHEMES}/anime?q={query}"
                    f"&include=animethemes.song.artists,images")
            data = requests.get(url, timeout=15).json()
            anime_list = data.get("anime", [])
            if not anime_list:
                self.after(0, self._log, "Nothing found – try Romaji spelling.")
            for anime in anime_list:
                self.after(0, self._add_card, anime)
        except Exception as exc:
            self.after(0, self._log, f"API error: {exc}")
        finally:
            self.after(0, lambda: self.search_btn.configure(
                state="normal", text="FIND SONGS"))

    def _add_card(self, anime: dict):
        card = ctk.CTkFrame(self.scroll, fg_color=CARD_BG,
                            corner_radius=10, border_width=1, border_color="#222")
        card.pack(fill="x", pady=15, padx=15)

        # بوستر الأنمي — للعرض في الواجهة فقط
        images     = anime.get("images", [])
        poster_url = pick_poster_url(images)

        if poster_url:
            try:
                raw    = requests.get(poster_url, timeout=10).content
                ctkimg = ctk.CTkImage(Image.open(io.BytesIO(raw)), size=(110, 160))
                self.image_refs.append(ctkimg)
                ctk.CTkLabel(card, image=ctkimg, text="").pack(
                    side="left", padx=15, pady=15)
            except Exception as e:
                print(f"  [card image] {e}")

        det  = ctk.CTkFrame(card, fg_color="transparent")
        det.pack(side="left", fill="both", expand=True, pady=15)

        name = anime.get("name", "Unknown")
        ctk.CTkLabel(det, text=name.upper(), font=("Arial", 18, "bold"),
                     text_color=ACCENT_RED, anchor="w").pack(fill="x")

        for theme in anime.get("animethemes", []):
            t_type  = theme.get("type", "OP")
            seq     = theme.get("sequence") or ""
            song    = theme.get("song") or {}
            title   = song.get("title", "Unknown")
            artists = ", ".join(a.get("name", "") for a in song.get("artists", []))
            var     = ctk.StringVar(value="off")
            ctk.CTkCheckBox(
                det, variable=var, onvalue="on", offvalue="off",
                text=f"[{t_type}{seq}]  {title}  —  {artists}",
                fg_color=ACCENT_RED, border_color=ACCENT_RED,
                text_color="#bbb"
            ).pack(anchor="w", pady=2)
            self.all_songs_data.append({
                "var":    var,
                "anime":  name,
                "title":  title,
                "artist": artists,
                "label":  f"{t_type}{seq}",
                # لا نحفظ poster_url هنا — الصورة ستأتي من YouTube
            })

        if self.all_songs_data:
            self.dl_btn.configure(state="normal")

    # ─────────────────────── Download ─────────────
    def start_download(self):
        selected = [s for s in self.all_songs_data if s["var"].get() == "on"]
        if not selected:
            self._log("Select at least one song first!")
            return
        self.dl_btn.configure(state="disabled", text="PROCESSING…")
        threading.Thread(target=self._engine, args=(selected,), daemon=True).start()

    def _engine(self, items: list[dict]):
        for item in items:
            self.after(0, self._log, f"⏬  {item['label']}  {item['title']}")

            folder = os.path.join("downloads", sanitize(item["anime"]))
            os.makedirs(folder, exist_ok=True)
            stem   = f"{item['label']} - {sanitize(item['title'])}"

            tracked:       list[str] = []
            yt_thumbnail:  list[str] = []

            def _hook(d, _t=tracked, _th=yt_thumbnail):
                if d.get("status") == "finished":
                    _t.append(d.get("filename", ""))
                    # نجيب thumbnail الفيديو مباشرة من info_dict
                    info = d.get("info_dict", {})
                    thumb = ""
                    # أفضل thumbnail متاح
                    for t in reversed(info.get("thumbnails") or []):
                        if t.get("url"):
                            thumb = t["url"]
                            break
                    if not thumb:
                        thumb = info.get("thumbnail", "")
                    if thumb and not _th:
                        _th.append(thumb)

            ydl_opts = {
                "format":   "bestaudio/best",
                "outtmpl":  os.path.join(folder, f"{stem}.%(ext)s"),
                "postprocessors": [{
                    "key":              "FFmpegExtractAudio",
                    "preferredcodec":   "mp3",
                    "preferredquality": "320",
                }],
                "progress_hooks":     [_hook],
                "quiet":              True,
                "nocheckcertificate": True,
            }

            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    q = f"{item['title']} {item['artist']} anime full version"
                    ydl.extract_info(f"ytsearch1:{q}", download=True)

                # مسار MP3 الحقيقي
                if tracked:
                    mp3 = os.path.splitext(tracked[0])[0] + ".mp3"
                else:
                    mp3 = os.path.join(folder, f"{stem}.mp3")

                # صورة الغلاف = thumbnail الفيديو الخاص بهذه الأغنية
                cover_url = yt_thumbnail[0] if yt_thumbnail else ""

                if cover_url:
                    self.after(0, self._log, "  🖼  Embedding YouTube thumbnail…")
                else:
                    self.after(0, self._log, "  ⚠️  No thumbnail found.")

                ok = embed_cover_from_url(
                    mp3, cover_url,
                    title=item["title"],
                    artist=item["artist"],
                    album=item["anime"],
                )
                tag = "✅" if ok else "⚠️  saved (no art)"
                self.after(0, self._log, f"  {tag}  {stem}")

            except Exception as exc:
                self.after(0, self._log, f"  ❌  {item['title']} — {exc}")

        self.after(0, lambda: self.dl_btn.configure(
            state="normal", text="DOWNLOAD SELECTED"))
        self.after(0, self._log, "🔥  ALL DONE!")


if __name__ == "__main__":
    app = AnimeRedDownloader()
    app.mainloop()