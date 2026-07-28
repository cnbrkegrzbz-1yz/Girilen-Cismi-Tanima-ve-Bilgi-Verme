# Endüstriyel Görsel Denetim Aracı

Özel bir HTML/CSS/JS arayüzü + [FastAPI](https://fastapi.tiangolo.com/) backend'i ile çalışan, görsel tabanlı endüstriyel parça/bileşen denetim aracı. Yüklenen bir fotoğrafı analiz ederek parça hakkında bir değerlendirme üretir.

## Kullanılan Model

- **qwen2.5vl:7b** — [Ollama](https://ollama.com) üzerinden çalıştırılan bir görsel-dil modeli (VLM). Görseli doğrudan yorumlayarak metin analiz çıktısı üretir; ayrı bir nesne tespit/segmentasyon modeli kullanılmaz.
- **llama3.1** — VLM'in ürettiği ham görsel tanımını, kullanıcının sorusuna göre temellendirilmiş (halüsinasyon yapmayan) bir mühendislik yanıtına dönüştüren mantık motoru.

## Mimari

- **Backend** (`backend/main.py`) — FastAPI. `POST /analiz` (görsel + soru alır, VLM→LLM pipeline'ını çalıştırır, yanıtı JSON olarak döner), `GET /health` (Ollama bağlantı durumu), ve statik frontend dosyalarını aynı sunucudan servis eder (tek komutla çalışır, CORS derdi yok).
- **Frontend** (`frontend/`) — framework'süz, sade HTML/CSS/JS. Koyu glassmorphism tasarım (blur, glow, gradyan buton), sürükle-bırak görsel yükleme, canlı bağlantı durumu göstergesi, açılır-kapanır "Teknik Detaylar" paneli.
- Pipeline mantığı (prompt'lar, JSON doğrulama, retry/halüsinasyon koruması) `backend/main.py` içinde — dil karışması ve halüsinasyon problemlerini 3 aşamalı JSON pipeline mimarisi ve deterministik çıktı şablonlarıyla çözer.

## Sistem Gereksinimleri

Ağır iş yükü (7B parametreli VLM+LLM çıkarımı) Ollama'yı çalıştıran makinede olur:

- GPU: NVIDIA GPU, 8 GB+ VRAM önerilir (akıcı/hızlı çıkarım için)
- RAM: GPU yoksa CPU modunda çalıştırmak için 16 GB+ RAM önerilir (belirgin şekilde yavaş olur)
- Disk: model ağırlıkları için ~5-6 GB boş alan

## Kurulum ve Çalıştırma

Önce [Ollama](https://ollama.com) kurulu olmalı ve modeller çekilmiş olmalı:

```bash
ollama pull qwen2.5vl:7b
ollama pull llama3.1
```

Ardından:

```bash
pip install -r requirements.txt
python backend/main.py
```

Tarayıcıda **http://127.0.0.1:8000/** adresini açın.

Ollama sunucu adresi kod içine gömülü değildir, ortam değişkeni üzerinden okunur (IP'nin herkese açık depoda görünmemesi için). `.env.example` dosyasını `.env` olarak kopyalayıp kendi sunucu adresinizi girin:

```bash
cp .env.example .env
```

```
SUNUCU_URL=http://<ollama-sunucu-ip-adresi>:11434
```

`.env` dosyası `.gitignore`'da olduğu için GitHub'a asla yüklenmez. Ortam değişkeni ayarlanmazsa kod varsayılan olarak `http://localhost:11434` adresini kullanır.
