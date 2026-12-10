# SmartStudent (@SmartStudent_talaba_bot)

Talabalar uchun Telegram bot: **mustaqil ish** (DOCX + PDF) va **slayd** (PPTX + PDF) tayyorlaydi.
O'zbek va rus tillarida, 3 ta umumiy bepul fayl, undan keyin buyurtma bo'yicha to'lov.

> **Muhim:** hozir pullik AI API talab qilinmaydi. `MockAIProvider` namunaviy (demo) mazmun yaratadi va
> hujjatda hamda bot xabarida "DEMO REJIM" deb ko'rsatiladi. To'lov ham faqat **TEST (mock)** rejimida.

## Imkoniyatlar
- `/start`, til tanlash (uz/ru), ro'yxatdan o'tish (Telegram ID, ism, username) — qayta ro'yxatdan o'tkazmaydi
- Menyu: Mustaqil ish, Slayd, Mening ishlarim, Profilim, Premium va narxlar, Yordam va aloqa (hammasi ishlaydi)
- FSM: mustaqil ish (fan, mavzu, sahifa, universitet*, ism*, guruh*), slayd (mavzu, fan, 5/10/15/20, 4 dizayn)
- Umumiy 3 bepul fayl: faqat **muvaffaqiyatli** yaratilgan fayl hisoblanadi; xato bepul limitni kamaytirmaydi
- Narxlar (2 990 / 3 990 so'm) va limit faqat `.env`/`app/core/config.py` da
- Pullik buyurtma: unikal order ID, to'lov yozuvi, imzo/summa/order ID tekshiruvi, takroriy to'lov hisoblanmaydi
- Admin panel (`/admin`, faqat `ADMIN_ID`): statistika, foydalanuvchilar, ID bo'yicha qidirish, buyurtmalar tarixi,
  shaxsiy xabar/murojaatga javob, e'lon yuborish, xatoliklar jurnali + real vaqtda bildirishnomalar
- PostgreSQL + SQLAlchemy 2 + Alembic; ma'lumotlar qayta ishga tushganda saqlanadi

## Noldan ishga tushirish (Windows, PowerShell)

1. **Python 3.13** o'rnating (python.org, "Add to PATH" ni belgilang).
2. Loyiha papkasida:
   ```
   cd C:\SmartStudent
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. **Bot tokeni:** Telegramda @BotFather → `/newbot` (yoki mavjud bot uchun `/token`) → tokenni `.env` dagi `BOT_TOKEN=` ga yozing.
   Tokenni hech kimga bermang va GitHub'ga yuklamang (`.env` `.gitignore` da).
4. **Admin ID:** @userinfobot ga yozing, olgan raqamingizni `.env` dagi `ADMIN_ID=` ga yozing.
5. **Baza** (ikki yo'ldan biri):
   - *Tezkor sinov (PostgreSQL shart emas):* `.env` da
     `DATABASE_URL=sqlite+aiosqlite:///smartstudent.db`
   - *Asosiy (PostgreSQL):* PostgreSQL o'rnating, baza yarating (`CREATE DATABASE smartstudent;`), so'ng
     `DATABASE_URL=postgresql+asyncpg://USER:PAROL@localhost:5432/smartstudent`
6. **Jadvallarni yarating:** `alembic upgrade head`
7. **Ishga tushiring:** `python main.py` — Telegramda botga `/start` yuboring.

AI kalitisiz hammasi demo rejimda ishlaydi. Keyinchalik haqiqiy AI uchun `.env` da `AI_PROVIDER=openai`,
`OPENAI_API_KEY=...` va `pip install openai` (kalit yo'q yoki API ishlamasa bot avtomatik mock'ga qaytadi).

## Testlar
```
python -m pytest
```
Testlar alohida SQLite bazada va soxta Telegram sessiyasida ishlaydi: haqiqiy token, internet va PostgreSQL kerak emas.

## To'lov haqida
- `PAYMENT_PROVIDER=mock`: botdagi "Test to'lovni tasdiqlash" tugmasi provider callbackini taqlid qiladi.
  Callback baribir serverda tekshiriladi (HMAC imzo, summa, order ID, takroriylik). Haqiqiy pul olinmaydi.
- **Chek rasmi bilan avtomatik tasdiqlash yo'q** (soxtalashtirish oson). Faqat provider callbacki ishonchli.
- Click/Payme: `app/services/payments/base.py` dagi `PaymentProvider` ni rasmiy merchant API hujjatlari asosida amalga
  oshirib, `get_payment_provider()` ga ulang. Hozir ulanmagan provayder tanlansa pullik buyurtmalar o'chiriladi (bot ishlayveradi).

## Arxitektura
```
main.py                      ishga tushirish (token/jadval tekshiruvi, polling)
app/core/config.py           .env sozlamalari, narxlar, limit
app/bot/                     handlers/ keyboards/ middlewares/ filters/ setup.py
app/database/                models/ repositories/ session.py
app/services/ai/             AIProvider, MockAIProvider, OpenAIProvider, ResilientProvider
app/services/documents/      DOCX, PDF   |  presentations/  PPTX, slayd-PDF
app/services/payments/       PaymentProvider, Mock, PaymentService (callback tekshiruvi)
app/services/orders.py       buyurtma, bepul limit, generatsiya
app/localization/texts.py    uz/ru matnlar
migrations/                  Alembic
generated/                   yaratilgan fayllar (git'ga kirmaydi)
```

## Cheklovlar (halol ro'yxat)
- FSM holati xotirada (MemoryStorage): bot qayta ishga tushsa, yarim to'ldirilgan anketa yo'qoladi (buyurtmalar saqlanadi).
- Adabiyotlar ro'yxati hozir namunaviy va "tekshirilmagan" deb belgilangan; haqiqiy AI ulansa ham manbalarni tekshirib bo'lmaydi.
- Admin interfeysi o'zbek tilida.
- Haqiqiy Telegram va PostgreSQL bilan sinov sizning kompyuteringizda qilinishi kerak (men faqat SQLite va soxta sessiyada sinadim).
