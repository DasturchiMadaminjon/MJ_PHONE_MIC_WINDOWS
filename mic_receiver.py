import socket
import threading
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk

import numpy as np
import sounddevice as sd

DEFAULT_UDP_PORT = 50005
DEFAULT_SAMPLE_RATE = 48000
DEFAULT_CHANNELS = 1
VBCABLE_URL = "https://vb-audio.com/Cable/"
DEFAULT_BUFFER_MS_WIFI = 60
DEFAULT_BUFFER_MS_BT = 100
MIN_BUFFER_MS = 20
MAX_BUFFER_MS = 500

GUIDE_TEXT = """MJ PHONE MIC — TO'LIQ FOYDALANISH YO'RIQNOMASI

1. VB-CABLE DRAYVERINI O'RNATISH (BIR MARTA, MAJBURIY)
   • Ushbu .exe ichida Python va barcha kerakli kutubxonalar bor,
     lekin har bir kompyuterda VB-CABLE virtual drayveri bir marta
     o'rnatilgan bo'lishi shart — aks holda CABLE Input / CABLE Output
     qurilmalari ko'rinmaydi.
   • "VB-CABLE yuklash" tugmasini bosib rasmiy saytdan
     VBCABLE_Driver_Pack46.zip arxivini yuklab oling.
   • Arxivni papkaga chiqarib oling (Extract All / Извлечь всё).
   • VBCABLE_Setup_x64.exe faylini o'ng tugma bilan
     "Administrator sifatida ishga tushirish" (Запуск от имени администратора)
     orqali oching va Install Driver tugmasini bosing.
   • O'rnatish tugagach, kompyuterni qayta yoqing (Restart).

2. TELEFONGA ILOVANI O'RNATISH
   • Telefonga MJ Phone Mic (.apk) ilovasini o'rnating.
   • Ilova ochilganda Mikrofon (va Bluetooth) ruxsatlarini bering.

3. WI-FI (UDP) ORQALI ULASH (ENG TINIQ VA ENG KAM KECHIKISH)
   • Telefon va kompyuter bitta Wi-Fi tarmog'ida bo'lishi kerak.
   • Kompyuter dasturida:
     - Ulanish turi: Wi-Fi (UDP)
     - UDP Port: 50005
     - Chastota: 48000
     - Chiqish qurilmasi: CABLE Input (VB-Audio Virtual Cable)
     - "Ishga tushirish" tugmasini bosing.
   • Telefondagi MJ Phone Mic ilovasida:
     - Wi-Fi (UDP) ni tanlang.
     - Kompyuter oynasining tepasida ko'rinib turgan Wi-Fi IP manzilini yozing.
     - Port: 50005, Chastota: 48000 Hz.
     - "Ulanish va uzatish" tugmasini bosing.

4. BLUETOOTH (SPP) ORQALI ULASH
   • Windows 11 (Win + I → Bluetooth и устройства) da telefonni kompyuter
     bilan juftlab (pair) qo'ying.
   • Kompyuter dasturida:
     - Ulanish turi: Bluetooth (SPP)
     - RFCOMM Kanal: 5 (agar band bo'lsa: 6, 7 yoki 10 ni sinab ko'ring)
     - Chastota: 16000 (Bluetooth'da eng yengil va barqaror)
     - Chiqish qurilmasi: CABLE Input (VB-Audio Virtual Cable)
     - "Ishga tushirish" tugmasini bosing.
   • Telefonda Bluetooth (SPP) ni tanlang, kompyuteringizni va xuddi shu
     RFCOMM kanal raqamini (5) hamda 16000 Hz chastotani tanlab,
     "Ulanish va uzatish" ni bosing.

5. TELEGRAM, ZOOM, DISCORD VA OBS DA ISHLATISH
   • Dasturning ovoz/mikrofon sozlamalariga kiring.
   • Mikrofon (Input) sifatida "CABLE Output (VB-Audio Virtual Cable)"
     qurilmasini tanlang.
   • Eslatma: CABLE Input ovozni noutbuk karnayiga emas, virtual mikrofonga
     yuboradi (aks-sado bo'lmasligi uchun). O'zingizning ovozingizni eshitib
     sinamoqchi bo'lsangiz, vaqtincha Chiqish qurilmasidan Speakers / Динамики
     ni tanlang yoki Windows'da (Win + R → mmsys.cpl → Запись → CABLE Output →
     Прослушать → "Прослушивать с данного устройства") ni yoqing.

6. MUAMMOLARNI BARTARAF ETISH
   • [WinError 10048]: RFCOMM kanal band. Kanalni 5 → 6 → 7 ga o'zgartiring.
   • Ovoz chiqmayapti: kompyuterdagi "Ovoz darajasi" chiziqchasi qimirlayotganini
     tekshiring. Qimirlamasa, telefonda mikrofon ruxsati va Mute holatini ko'ring.
   • Ovoz kech kelyapti / xirillayapti: Bluetooth'da Chastotani 16000 Hz qiling
     yoki Wi-Fi (UDP, 48000 Hz) rejimiga o'ting.
   • Wi-Fi ulanmayapti: Windows Firewall ruxsat so'raganda Allow (Разрешить) bosing.
"""


def get_local_ip() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def list_output_devices() -> list[tuple[int, str]]:
    devices = []
    for idx, dev in enumerate(sd.query_devices()):
        if dev["max_output_channels"] > 0:
            devices.append((idx, f"{idx}: {dev['name']}"))
    return devices


def has_vbcable(devices: list[tuple[int, str]]) -> bool:
    return any("cable input" in name.lower() for _, name in devices)


class AudioEngine:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buffer = np.zeros(0, dtype=np.float32)
        self.max_buffer_samples = int(DEFAULT_SAMPLE_RATE * 0.30)
        self.target_buffer_samples = int(DEFAULT_SAMPLE_RATE * 0.12)
        self.prefill_samples = int(DEFAULT_SAMPLE_RATE * 0.08)
        self._primed = False
        self.underruns = 0

        self.running = False
        self.muted = False
        self.gain = 1.0
        self.level = 0.0
        self.packets = 0
        self.sample_rate = DEFAULT_SAMPLE_RATE
        self.stream: sd.OutputStream | None = None
        self.net_thread: threading.Thread | None = None
        self.sock: socket.socket | None = None
        self.client_sock: socket.socket | None = None
        self.status_callback = None

    def set_status(self, msg: str) -> None:
        if self.status_callback:
            self.status_callback(msg)

    def _clear_buffer(self) -> None:
        with self._lock:
            self._buffer = np.zeros(0, dtype=np.float32)

    def _push_pcm(self, raw_bytes: bytes) -> None:
        if not raw_bytes or self.muted:
            return
        even_len = len(raw_bytes) - (len(raw_bytes) % 2)
        if even_len <= 0:
            return

        samples = np.frombuffer(raw_bytes[:even_len], dtype="<i2").astype(np.float32)
        samples *= (self.gain / 32768.0)
        np.clip(samples, -1.0, 1.0, out=samples)

        rms = float(np.sqrt(np.mean(samples * samples))) if len(samples) else 0.0
        self.level = min(1.0, rms * 3.5)
        self.packets += 1

        with self._lock:
            if self._buffer.size == 0:
                self._buffer = samples
            else:
                self._buffer = np.concatenate((self._buffer, samples))
            if self._buffer.size > self.max_buffer_samples:
                self._buffer = self._buffer[-self.target_buffer_samples:]

    def _audio_callback(self, outdata, frames, time_info, status) -> None:
        with self._lock:
            avail = self._buffer.size
            if not self._primed:
                # Jitter buffer: to'planmaguncha jim turamiz, keyin bir tekis ijro etamiz.
                if avail >= self.prefill_samples:
                    self._primed = True
                else:
                    outdata[:, 0] = 0.0
                    self.level *= 0.85
                    return
            if avail >= frames:
                outdata[:, 0] = self._buffer[:frames]
                self._buffer = self._buffer[frames:]
            else:
                # Underrun: bor narsani chiqaramiz va qayta to'ldirishni kutamiz.
                outdata[:avail, 0] = self._buffer
                outdata[avail:, 0] = 0.0
                self._buffer = np.zeros(0, dtype=np.float32)
                self._primed = False
                self.underruns += 1
                self.level *= 0.85

    def _run_udp(self, port: int) -> None:
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
            sock.bind(("0.0.0.0", port))
            sock.settimeout(0.5)
            self.sock = sock
            self.set_status(f"Wi-Fi (UDP) kutilmoqda: {get_local_ip()}:{port}")

            while self.running:
                try:
                    data, addr = sock.recvfrom(8192)
                except socket.timeout:
                    continue
                except OSError:
                    break
                if data:
                    self._push_pcm(data)
                    if self.packets == 1:
                        self.set_status(f"Ulandi (Wi-Fi): {addr[0]}")
        except Exception as exc:
            self.set_status(f"UDP xatosi: {exc}")
        finally:
            if self.sock:
                try:
                    self.sock.close()
                except OSError:
                    pass
                self.sock = None

    def _run_bluetooth(self, channel: int) -> None:
        if not hasattr(socket, "AF_BLUETOOTH"):
            self.set_status("Bu Python versiyasi AF_BLUETOOTH ni qo'llamaydi (Wi-Fi ishlating).")
            return
        try:
            srv = socket.socket(socket.AF_BLUETOOTH, socket.SOCK_STREAM, socket.BTPROTO_RFCOMM)
            srv.bind((socket.BDADDR_ANY, channel))
            srv.listen(1)
            srv.settimeout(0.5)
            self.sock = srv
            self.set_status(f"Bluetooth (RFCOMM kanal {channel}) kutilmoqda...")

            while self.running:
                try:
                    client, addr = srv.accept()
                except socket.timeout:
                    continue
                except OSError:
                    break

                self.client_sock = client
                client.settimeout(0.5)
                self.set_status(f"Ulandi (Bluetooth): {addr[0]}")
                carry = bytearray()
                while self.running:
                    try:
                        chunk = client.recv(2048)
                    except socket.timeout:
                        continue
                    except OSError:
                        break
                    if not chunk:
                        break
                    carry.extend(chunk)
                    ready = len(carry) - (len(carry) % 2)
                    if ready > 0:
                        self._push_pcm(bytes(carry[:ready]))
                        del carry[:ready]

                try:
                    client.close()
                except OSError:
                    pass
                self.client_sock = None
                if self.running:
                    self.set_status(f"Bluetooth uzildi. Qayta ulanish kutilmoqda (kanal {channel})...")
        except Exception as exc:
            self.set_status(f"Bluetooth xatosi: {exc}")
        finally:
            if self.client_sock:
                try:
                    self.client_sock.close()
                except OSError:
                    pass
                self.client_sock = None
            if self.sock:
                try:
                    self.sock.close()
                except OSError:
                    pass
                self.sock = None

    def start(self, mode: str, port_or_ch: int, device_idx: int, sample_rate: int, buffer_ms: int) -> None:
        self.stop()
        self.sample_rate = sample_rate
        # Bufer kattaligi (ms): kichik = kam kechikish, lekin tarmoq beqaror bo'lsa uzilishlar.
        buf = max(MIN_BUFFER_MS, min(MAX_BUFFER_MS, buffer_ms)) / 1000.0
        self.prefill_samples = int(sample_rate * buf)
        self.target_buffer_samples = int(sample_rate * buf * 1.5)
        self.max_buffer_samples = int(sample_rate * buf * 3.0)
        self._primed = False
        self.underruns = 0

        self.packets = 0
        self.level = 0.0
        self._clear_buffer()
        self.running = True

        blocksize = max(128, int(sample_rate * 0.01))
        self.stream = sd.OutputStream(
            device=device_idx,
            samplerate=sample_rate,
            channels=DEFAULT_CHANNELS,
            dtype="float32",
            latency="low",
            blocksize=blocksize,
            callback=self._audio_callback,
        )
        self.stream.start()

        target = self._run_udp if mode == "wifi" else self._run_bluetooth
        self.net_thread = threading.Thread(target=target, args=(port_or_ch,), daemon=True)
        self.net_thread.start()

    def stop(self) -> None:
        self.running = False
        if self.client_sock:
            try:
                self.client_sock.close()
            except OSError:
                pass
            self.client_sock = None
        if self.sock:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None
        if self.stream:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None
        self.level = 0.0
        self._clear_buffer()


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("MJ Phone Mic — Qabul qiluvchi (Windows)")
        self.geometry("490x550")
        self.resizable(False, False)
        self.configure(bg="#141821")

        self.engine = AudioEngine()
        self.engine.status_callback = self._update_status_threadsafe
        self.devices = list_output_devices()

        self._build_ui()
        self._check_vbcable_notice()
        self._poll_meter()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_ui(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TLabel", background="#141821", foreground="#e6edf3", font=("Segoe UI", 10))
        style.configure("Header.TLabel", font=("Segoe UI", 14, "bold"), foreground="#58a6ff")
        style.configure("Muted.TLabel", font=("Segoe UI", 9), foreground="#8b949e")
        style.configure("TRadiobutton", background="#141821", foreground="#e6edf3", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=6)
        style.configure("Small.TButton", font=("Segoe UI", 9, "bold"), padding=4)

        pad = {"padx": 18, "pady": 5}

        # Header + IP
        header_row = tk.Frame(self, bg="#141821")
        header_row.pack(fill="x", padx=18, pady=(14, 0))
        ttk.Label(header_row, text="MJ Phone Mic (Windows)", style="Header.TLabel").pack(side="left")
        ttk.Button(header_row, text="Yo'riqnoma", style="Small.TButton", command=self._open_guide).pack(side="right")

        ttk.Label(self, text=f"Kompyuter Wi-Fi IP: {get_local_ip()}", style="Muted.TLabel").pack(anchor="w", padx=18, pady=(2, 8))

        # VB-CABLE notice banner
        self.notice_frame = tk.Frame(self, bg="#2b2113", highlightbackground="#d29922", highlightthickness=1)
        self.notice_frame.pack(fill="x", padx=18, pady=(0, 8))
        self.notice_label = tk.Label(
            self.notice_frame,
            text="",
            bg="#2b2113",
            fg="#f0c674",
            font=("Segoe UI", 9),
            justify="left",
            wraplength=430,
        )
        self.notice_label.pack(anchor="w", padx=10, pady=(6, 4))
        notice_btns = tk.Frame(self.notice_frame, bg="#2b2113")
        notice_btns.pack(fill="x", padx=10, pady=(0, 6))
        ttk.Button(
            notice_btns,
            text="VB-CABLE yuklab olish (saytga o'tish)",
            style="Small.TButton",
            command=self._open_vbcable_site,
        ).pack(side="left")

        # Mode
        mode_frame = tk.Frame(self, bg="#141821")
        mode_frame.pack(fill="x", **pad)
        ttk.Label(mode_frame, text="Ulanish turi:").pack(side="left", padx=(0, 12))
        self.mode_var = tk.StringVar(value="wifi")
        ttk.Radiobutton(mode_frame, text="Wi-Fi (UDP)", variable=self.mode_var, value="wifi", command=self._on_mode_change).pack(side="left", padx=6)
        ttk.Radiobutton(mode_frame, text="Bluetooth (SPP)", variable=self.mode_var, value="bt", command=self._on_mode_change).pack(side="left", padx=6)

        # Port / Channel & Sample Rate
        net_frame = tk.Frame(self, bg="#141821")
        net_frame.pack(fill="x", **pad)
        self.port_label = ttk.Label(net_frame, text="UDP Port:")
        self.port_label.pack(side="left")
        self.port_var = tk.StringVar(value=str(DEFAULT_UDP_PORT))
        ttk.Entry(net_frame, textvariable=self.port_var, width=10).pack(side="left", padx=(6, 18))

        ttk.Label(net_frame, text="Chastota:").pack(side="left")
        self.sr_var = tk.StringVar(value=str(DEFAULT_SAMPLE_RATE))
        ttk.Combobox(net_frame, textvariable=self.sr_var, values=["48000", "44100", "16000"], width=8, state="readonly").pack(side="left", padx=6)

        # Buffer (latency) row
        buf_frame = tk.Frame(self, bg="#141821")
        buf_frame.pack(fill="x", **pad)
        ttk.Label(buf_frame, text="Bufer (ms) — kam = tez, ko'p = barqaror:").pack(side="left")
        self.buf_var = tk.StringVar(value=str(DEFAULT_BUFFER_MS_WIFI))
        ttk.Entry(buf_frame, textvariable=self.buf_var, width=6).pack(side="left", padx=(8, 0))

        # Output device + Refresh
        dev_frame = tk.Frame(self, bg="#141821")
        dev_frame.pack(fill="x", **pad)
        ttk.Label(dev_frame, text="Chiqish qurilmasi (VB-CABLE):").pack(anchor="w", pady=(0, 4))
        dev_row = tk.Frame(dev_frame, bg="#141821")
        dev_row.pack(fill="x")
        self.dev_var = tk.StringVar()
        self.dev_combo = ttk.Combobox(dev_row, textvariable=self.dev_var, state="readonly")
        self.dev_combo.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(dev_row, text="Yangilash", style="Small.TButton", command=self._refresh_devices).pack(side="right")
        self._populate_devices()

        # Gain
        gain_frame = tk.Frame(self, bg="#141821")
        gain_frame.pack(fill="x", **pad)
        self.gain_label = ttk.Label(gain_frame, text="Kuchaytirish (Gain): 100%")
        self.gain_label.pack(anchor="w")
        self.gain_var = tk.DoubleVar(value=1.0)
        gain_scale = ttk.Scale(gain_frame, from_=0.2, to=3.0, variable=self.gain_var, command=self._on_gain)
        gain_scale.pack(fill="x", pady=4)

        # Level meter
        meter_frame = tk.Frame(self, bg="#141821")
        meter_frame.pack(fill="x", **pad)
        ttk.Label(meter_frame, text="Ovoz darajasi:").pack(anchor="w")
        self.meter = ttk.Progressbar(meter_frame, maximum=100, length=450)
        self.meter.pack(fill="x", pady=4)

        # Main action buttons
        btn_frame = tk.Frame(self, bg="#141821")
        btn_frame.pack(fill="x", padx=18, pady=(12, 6))
        self.start_btn = ttk.Button(btn_frame, text="Ishga tushirish", command=self._toggle_start)
        self.start_btn.pack(side="left", expand=True, fill="x", padx=(0, 6))
        self.mute_btn = ttk.Button(btn_frame, text="Ovozni o'chirish", command=self._toggle_mute)
        self.mute_btn.pack(side="left", expand=True, fill="x", padx=(6, 0))

        self.status_var = tk.StringVar(value="Tayyor. Wi-Fi (48000) yoki Bluetooth (16000) ni tanlang.")
        ttk.Label(self, textvariable=self.status_var, style="Muted.TLabel", wraplength=450).pack(anchor="w", padx=18, pady=(6, 4))

    def _populate_devices(self) -> None:
        dev_names = [name for _, name in self.devices]
        self.dev_combo["values"] = dev_names
        if not dev_names:
            self.dev_var.set("")
            return
        default_idx = 0
        for i, name in enumerate(dev_names):
            if "cable input" in name.lower():
                default_idx = i
                break
        self.dev_var.set(dev_names[default_idx])

    def _refresh_devices(self) -> None:
        try:
            sd._terminate()
            sd._initialize()
        except Exception:
            pass
        self.devices = list_output_devices()
        self._populate_devices()
        self._check_vbcable_notice()
        self.status_var.set("Audio qurilmalar ro'yxati yangilandi.")

    def _check_vbcable_notice(self) -> None:
        if has_vbcable(self.devices):
            self.notice_frame.config(bg="#13261c", highlightbackground="#2ea043")
            self.notice_label.config(
                bg="#13261c",
                fg="#7ee787",
                text="VB-CABLE aniqlandi. Eslatma: boshqa kompyuterda ham VB-CABLE bir marta o'rnatilgan bo'lishi kerak — aks holda CABLE Input / CABLE Output ko'rinmaydi.",
            )
            for child in self.notice_frame.winfo_children():
                if isinstance(child, tk.Frame):
                    child.config(bg="#13261c")
        else:
            self.notice_frame.config(bg="#2b1919", highlightbackground="#f85149")
            self.notice_label.config(
                bg="#2b1919",
                fg="#ffa198",
                text="Ogohlantirish: VB-CABLE drayveri topilmadi! Telegram/Zoom/OBS uchun CABLE Input / CABLE Output ko'rinishi uchun uni bir marta o'rnatib, kompyuterni qayta yoqing.",
            )
            for child in self.notice_frame.winfo_children():
                if isinstance(child, tk.Frame):
                    child.config(bg="#2b1919")

    def _open_vbcable_site(self) -> None:
        webbrowser.open(VBCABLE_URL)

    def _open_guide(self) -> None:
        win = tk.Toplevel(self)
        win.title("MJ Phone Mic — To'liq yo'riqnoma")
        win.geometry("600x520")
        win.configure(bg="#141821")
        win.transient(self)

        top = tk.Frame(win, bg="#141821")
        top.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(
            top,
            text="O'rnatish va ishlatish yo'riqnomasi",
            bg="#141821",
            fg="#58a6ff",
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left")
        ttk.Button(
            top,
            text="VB-CABLE yuklab olish",
            style="Small.TButton",
            command=self._open_vbcable_site,
        ).pack(side="right")

        text_frame = tk.Frame(win, bg="#141821")
        text_frame.pack(fill="both", expand=True, padx=14, pady=(0, 12))

        scrollbar = ttk.Scrollbar(text_frame)
        scrollbar.pack(side="right", fill="y")

        txt = tk.Text(
            text_frame,
            wrap="word",
            bg="#0d1117",
            fg="#e6edf3",
            font=("Consolas", 9),
            relief="flat",
            padx=12,
            pady=10,
            yscrollcommand=scrollbar.set,
        )
        txt.insert("1.0", GUIDE_TEXT.strip())
        txt.config(state="disabled")
        txt.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=txt.yview)

        ttk.Button(win, text="Yopish", command=win.destroy).pack(pady=(0, 12))

    def _on_mode_change(self) -> None:
        if self.mode_var.get() == "wifi":
            self.port_label.config(text="UDP Port:")
            self.port_var.set(str(DEFAULT_UDP_PORT))
            self.sr_var.set("48000")
            self.buf_var.set(str(DEFAULT_BUFFER_MS_WIFI))
        else:
            self.port_label.config(text="RFCOMM Kanal:")
            self.port_var.set("5")
            self.sr_var.set("16000")
            self.buf_var.set(str(DEFAULT_BUFFER_MS_BT))

    def _on_gain(self, _val=None) -> None:
        g = float(self.gain_var.get())
        self.engine.gain = g
        self.gain_label.config(text=f"Kuchaytirish (Gain): {int(g * 100)}%")

    def _toggle_mute(self) -> None:
        self.engine.muted = not self.engine.muted
        self.mute_btn.config(text="Ovozni yoqish" if self.engine.muted else "Ovozni o'chirish")

    def _toggle_start(self) -> None:
        if self.engine.running:
            self.engine.stop()
            self.start_btn.config(text="Ishga tushirish")
            self.status_var.set("To'xtatildi.")
            return

        if not self.dev_var.get():
            messagebox.showerror("Xatolik", "Chiqish qurilmasi topilmadi.")
            return

        try:
            port_or_ch = int(self.port_var.get().strip())
            sample_rate = int(self.sr_var.get().strip())
            dev_idx = int(self.dev_var.get().split(":")[0])
            buffer_ms = int(self.buf_var.get().strip())
            self.engine.start(self.mode_var.get(), port_or_ch, dev_idx, sample_rate, buffer_ms)
            self.start_btn.config(text="To'xtatish")
        except Exception as exc:
            messagebox.showerror("Xatolik", str(exc))

    def _update_status_threadsafe(self, msg: str) -> None:
        self.after(0, lambda: self.status_var.set(msg))

    def _poll_meter(self) -> None:
        self.meter["value"] = int(self.engine.level * 100)
        self.after(50, self._poll_meter)

    def _on_close(self) -> None:
        self.engine.stop()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()