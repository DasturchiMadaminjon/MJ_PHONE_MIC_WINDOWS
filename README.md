# MJ Phone Mic (Windows)

Telefonni kompyuter uchun simsiz mikrofonga aylantiradi. Telefon ovozni Wi-Fi (UDP) yoki Bluetooth orqali yuboradi, bu dastur uni qabul qilib, VB-CABLE virtual qurilmasiga uzatadi. Telegram, Zoom, Discord va OBS'da "CABLE Output" ni mikrofon sifatida tanlash mumkin.

Telefon ilovasi: [MJ_PHONE_MIC_ANDROID](https://github.com/DasturchiMadaminjon/MJ_PHONE_MIC_ANDROID)

## Imkoniyatlar
- Wi-Fi (UDP) va Bluetooth (SPP) orqali ulanish
- Sozlanadigan bufer (kechikish va barqarorlik o'rtasida tanlash)
- Ovoz darajasi ko'rsatkichi, kuchaytirish (gain) va ovozni o'chirish
- Windows uchun bitta `.exe` fayl sifatida yig'ish mumkin

## Talablar
- Windows 10/11 (64-bit)
- [VB-CABLE](https://vb-audio.com/Cable/) drayveri (har bir kompyuterga bir marta o'rnatiladi, keyin kompyuterni qayta yoqing)
- Python 3.14 (faqat manba koddan ishga tushirish uchun)

## Foydalanish
1. Telefonga Android ilovasini o'rnating va mikrofon ruxsatini bering.
2. Kompyuterda dasturni oching va chiqish qurilmasi sifatida **CABLE Input** ni tanlang.
3. **Wi-Fi (UDP):** port `50005`, chastota `48000`. Telefon va kompyuter bir tarmoqda bo'lsin. Telefonda kompyuter IP manzilini kiriting (dastur tepasida ko'rinadi).
4. **Bluetooth (SPP):** telefonni kompyuter bilan juftlang, RFCOMM kanal `5`, chastota `16000`. Telefonda ham xuddi shu kanal va chastotani kiriting.
5. Boshqa dasturlarda mikrofon sifatida **CABLE Output** ni tanlang.

Chastota ikkala tomonda bir xil bo'lishi shart. Mos kelmasa, ovoz sekin yoki tez eshitiladi.

## Manba koddan ishga tushirish
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-app.txt
.\.venv\Scripts\python.exe mic_receiver.py
```
Yoki `run_receiver.bat` ni ikki marta bosing.

## EXE yig'ish
`build_exe.bat` ni ishga tushiring. Tayyor fayl `dist\MJ_Phone_Mic.exe` da bo'ladi. Yig'ishdan oldin dastur yopiq bo'lishi kerak.

## Muammolarni bartaraf etish
| Muammo | Yechim |
|---|---|
| Ovoz kechikib keladi | "Bufer (ms)" qiymatini kamaytiring. Uzilsa, oshiring. Eng kam kechikish uchun Wi-Fi'dan foydalaning |
| Ovoz uzilib-uzilib keladi | Buferni oshiring, Wi-Fi signalini tekshiring |
| Wi-Fi ulanmayapti | Windows Firewall so'raganda "Разрешить" ni bosing |
| `WinError 10048` | RFCOMM kanal band, kanalni 5 dan 6 yoki 7 ga o'zgartiring |
| CABLE qurilmalari ko'rinmayapti | VB-CABLE o'rnatilmagan yoki kompyuter qayta yoqilmagan |
| EXE yig'ishda "Access is denied" | Ochiq turgan `MJ_Phone_Mic.exe` ni yoping |

## Litsenziya
Muallif: DasturchiMadaminjon
