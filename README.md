# Endüstriyel Görsel Denetim Aracı

[Gradio](https://www.gradio.app/) arayüzlü, görsel tabanlı endüstriyel parça/bileşen denetim aracı. Yüklenen bir fotoğrafı analiz ederek parça hakkında bir değerlendirme üretir.

## Kullanılan Model

- **qwen2.5vl:7b** — [Ollama](https://ollama.com) üzerinden çalıştırılan bir görsel-dil modeli (VLM). Görseli doğrudan yorumlayarak metin analiz çıktısı üretir; ayrı bir nesne tespit/segmentasyon modeli kullanılmaz.

## Mimari

Gradio web arayüzü → Ollama Client üzerinden yerel/LAN'daki Ollama sunucusuna görsel + prompt gönderimi → VLM'in ürettiği metin/JSON cevabın ayrıştırılıp arayüzde gösterilmesi. Denetim kayıtları loglanır.

## Sistem Gereksinimleri

Bu araç Ollama sunucusuna bağlanan hafif bir istemci; ağır iş yükü (7B parametreli VLM çıkarımı) Ollama'yı çalıştıran makinede olur — o makine için:

- GPU: NVIDIA GPU, 8 GB+ VRAM önerilir (akıcı/hızlı çıkarım için)
- RAM: GPU yoksa CPU modunda çalıştırmak için 16 GB+ RAM önerilir (belirgin şekilde yavaş olur)
- Disk: model ağırlıkları için ~5-6 GB boş alan

## Kurulum ve Çalıştırma

Önce [Ollama](https://ollama.com) kurulu olmalı ve `qwen2.5vl:7b` modeli çekilmiş olmalı:

```bash
ollama pull qwen2.5vl:7b
```

Ardından:

```bash
pip install -r requirements.txt
python duzenlenen.py
```

Ollama sunucu adresi kod içine gömülü değildir, ortam değişkeni üzerinden okunur (IP'nin herkese açık depoda görünmemesi için). `.env.example` dosyasını `.env` olarak kopyalayıp kendi sunucu adresinizi girin:

```bash
cp .env.example .env
```

```
SUNUCU_URL=http://<ollama-sunucu-ip-adresi>:11434
```

`.env` dosyası `.gitignore`'da olduğu için GitHub'a asla yüklenmez. Ortam değişkeni ayarlanmazsa kod varsayılan olarak `http://localhost:11434` adresini kullanır.
