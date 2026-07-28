const durumNokta = document.getElementById("durum-nokta");
const durumMetin = document.getElementById("durum-metin");
const durumYenileBtn = document.getElementById("durum-yenile-btn");

const yuklemeAlani = document.getElementById("yukleme-alani");
const gorselInput = document.getElementById("gorsel-input");
const yuklemeBos = document.getElementById("yukleme-bos");
const onizleme = document.getElementById("onizleme");

const form = document.getElementById("analiz-form");
const gonderBtn = document.getElementById("gonder-btn");

const sonucBos = document.getElementById("sonuc-bos");
const sonucYukleniyor = document.getElementById("sonuc-yukleniyor");
const sonucHata = document.getElementById("sonuc-hata");
const sonucCevap = document.getElementById("sonuc-cevap");

const teknikDetayMetni = document.getElementById("teknik-detay-metni");

async function durumKontrolEt() {
  durumNokta.className = "durum-nokta";
  durumMetin.textContent = "Kontrol ediliyor...";
  try {
    const res = await fetch("/health");
    const veri = await res.json();
    const saglikli = veri.durum === "healthy";
    durumNokta.classList.add(saglikli ? "ok" : "hata");
    durumMetin.textContent = veri.mesaj || (saglikli ? "Aktif" : "Bağlantı yok");
  } catch (e) {
    durumNokta.classList.add("hata");
    durumMetin.textContent = "Sunucuya ulaşılamadı";
  }
}

durumYenileBtn.addEventListener("click", durumKontrolEt);
durumKontrolEt();

function onizlemeGoster(dosya) {
  if (!dosya) return;
  onizleme.src = URL.createObjectURL(dosya);
  onizleme.hidden = false;
  yuklemeBos.hidden = true;
}

gorselInput.addEventListener("change", () => {
  onizlemeGoster(gorselInput.files[0]);
});

["dragover", "dragenter"].forEach((evt) => {
  yuklemeAlani.addEventListener(evt, (e) => {
    e.preventDefault();
    yuklemeAlani.classList.add("surukleniyor");
  });
});

["dragleave", "dragend"].forEach((evt) => {
  yuklemeAlani.addEventListener(evt, () => {
    yuklemeAlani.classList.remove("surukleniyor");
  });
});

yuklemeAlani.addEventListener("drop", (e) => {
  e.preventDefault();
  yuklemeAlani.classList.remove("surukleniyor");
  const dosya = e.dataTransfer.files[0];
  if (dosya) {
    gorselInput.files = e.dataTransfer.files;
    onizlemeGoster(dosya);
  }
});

function sonucDurumunuAyarla(durum, icerik) {
  sonucBos.hidden = durum !== "bos";
  sonucYukleniyor.hidden = durum !== "yukleniyor";
  sonucHata.hidden = durum !== "hata";
  sonucCevap.hidden = durum !== "cevap";

  if (durum === "hata") sonucHata.textContent = icerik;
  if (durum === "cevap") sonucCevap.textContent = icerik;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();

  gonderBtn.disabled = true;
  sonucDurumunuAyarla("yukleniyor");

  const formData = new FormData(form);

  try {
    const res = await fetch("/analiz", { method: "POST", body: formData });
    const veri = await res.json();

    if (!res.ok) {
      sonucDurumunuAyarla("hata", veri.detail || "Beklenmeyen bir hata oluştu.");
      return;
    }

    sonucDurumunuAyarla("cevap", veri.cevap);
    teknikDetayMetni.textContent = veri.teknik_detay || "(teknik detay yok)";
  } catch (e) {
    sonucDurumunuAyarla("hata", "Sunucuya ulaşılamadı. Backend'in çalıştığından emin olun.");
  } finally {
    gonderBtn.disabled = false;
  }
});
