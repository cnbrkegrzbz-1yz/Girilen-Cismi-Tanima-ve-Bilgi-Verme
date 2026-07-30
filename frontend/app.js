/* =====================================================================
   Endüstriyel Görsel Denetim — Arayüz Mantığı
   ---------------------------------------------------------------------
   Ağ katmanı (fetch /health ve POST /analiz) değişmemiştir; üzerine
   yalnızca arayüz iyileştirmeleri eklenmiştir.
   ===================================================================== */

/* ---------- Durum çubuğu ---------- */
const durumPill = document.getElementById("durum-pill");
const durumNokta = document.getElementById("durum-nokta");
const durumMetin = document.getElementById("durum-metin");
const durumYenileBtn = document.getElementById("durum-yenile-btn");

/* ---------- Yükleme alanı ---------- */
const yuklemeAlani = document.getElementById("yukleme-alani");
const gorselInput = document.getElementById("gorsel-input");
const yuklemeBos = document.getElementById("yukleme-bos");
const onizleme = document.getElementById("onizleme");
const dosyaBilgi = document.getElementById("dosya-bilgi");
const dosyaAd = document.getElementById("dosya-ad");
const dosyaBoyut = document.getElementById("dosya-boyut");
const dosyaKaldir = document.getElementById("dosya-kaldir");

/* ---------- Form ---------- */
const form = document.getElementById("analiz-form");
const gonderBtn = document.getElementById("gonder-btn");
const soruInput = document.getElementById("soru-input");
const soruSayac = document.getElementById("soru-sayac");
const oneriCipleri = document.querySelectorAll(".oneri-cip");

/* ---------- Sonuç ---------- */
const sonucBos = document.getElementById("sonuc-bos");
const sonucYukleniyor = document.getElementById("sonuc-yukleniyor");
const sonucHata = document.getElementById("sonuc-hata");
const sonucCevap = document.getElementById("sonuc-cevap");
const cevapArac = document.getElementById("cevap-arac");
const cevapSure = document.getElementById("cevap-sure");
const cevapKopyala = document.getElementById("cevap-kopyala");
const cevapKopyalaMetin = document.getElementById("cevap-kopyala-metin");
const gecenSure = document.getElementById("gecen-sure");

/* ---------- Teknik detay ---------- */
const teknikDetayMetni = document.getElementById("teknik-detay-metni");
const teknikKopyala = document.getElementById("teknik-kopyala");
const teknikKopyalaMetin = document.getElementById("teknik-kopyala-metin");

/* ---------- Denetim hattı (canlı telemetri rayı) ---------- */
const hatKabuk = document.querySelector(".hat-kabuk");
const hatAdimlari = Array.from(document.querySelectorAll(".hat-adim"));
const hatDurumMetni = document.getElementById("hat-durum-metni");

/* =====================================================================
   Denetim hattı
   ---------------------------------------------------------------------
   Backend tek bir yanıt döner; ara aşamaları canlı olarak bildirmez.
   Bu yüzden 01→02→03 geçişleri GEÇEN SÜREYE DAYALI BİR TAHMİNDİR ve
   arayüzde açıkça "tahmini" olarak etiketlenir. Kesin olarak bilinen iki
   şey uydurulmaz: geçen süre (gerçek ölçüm) ve son aşamanın tamamlanması
   (yalnızca yanıt gerçekten geldiğinde işaretlenir).

   Halüsinasyona karşı sertleştirilmiş bir üründe arayüzün de
   uydurmaması gerekir.
   ===================================================================== */
const HAT_TAKVIMI = [1500, 14000];   /* 01→02 ve 02→03 için tahmini geçiş anları */
let hatZamanlayicilari = [];
let hatAktifAsama = 0;

function hatZamanlayicilariniTemizle() {
  hatZamanlayicilari.forEach(clearTimeout);
  hatZamanlayicilari = [];
}

function hatAsamaAdi(sira) {
  const adim = hatAdimlari[sira];
  if (!adim) return "";
  const ad = adim.querySelector(".hat-ad");
  return ad ? ad.textContent.trim() : "";
}

function hatAsamayaGec(sira) {
  hatAktifAsama = sira;
  hatAdimlari.forEach((adim, k) => {
    adim.classList.remove("hatali");
    adim.classList.toggle("tamam", k < sira);
    adim.classList.toggle("aktif", k === sira);
  });
  const no = String(sira + 1).padStart(2, "0");
  hatDurumMetni.textContent = no + " · " + hatAsamaAdi(sira) + " — tahmini aşama";
}

function hattiCalistir() {
  if (!hatKabuk) return;
  hatZamanlayicilariniTemizle();
  hatKabuk.classList.remove("bitti", "hatali");
  hatKabuk.classList.add("calisiyor");
  hatAsamayaGec(0);
  HAT_TAKVIMI.forEach((ms, k) => {
    hatZamanlayicilari.push(setTimeout(() => hatAsamayaGec(k + 1), ms));
  });
}

function hattiTamamla(sureMetni) {
  if (!hatKabuk) return;
  hatZamanlayicilariniTemizle();
  hatKabuk.classList.remove("calisiyor", "hatali");

  /* Çıktı doğrulaması yanıtla birlikte gerçekten çalıştığı için 04 önce
     kehribar yanar, hemen ardından hattın tamamı yeşile kilitlenir. */
  hatAsamayaGec(hatAdimlari.length - 1);

  hatZamanlayicilari.push(setTimeout(() => {
    hatKabuk.classList.add("bitti");
    hatAdimlari.forEach((adim) => {
      adim.classList.remove("aktif", "hatali");
      adim.classList.add("tamam");
    });
    hatDurumMetni.textContent = "Tamamlandı · doğrulamadan geçti · " + sureMetni;
  }, 420));
}

function hattiDurdur(mesaj) {
  if (!hatKabuk) return;
  hatZamanlayicilariniTemizle();
  hatKabuk.classList.remove("calisiyor", "bitti");
  hatKabuk.classList.add("hatali");
  hatAdimlari.forEach((adim, k) => {
    adim.classList.remove("aktif");
    adim.classList.toggle("tamam", k < hatAktifAsama);
    adim.classList.toggle("hatali", k === hatAktifAsama);
  });
  hatDurumMetni.textContent = mesaj || "Durduruldu — hat tamamlanmadı";
}

/* =====================================================================
   Bağlantı durumu
   ===================================================================== */
async function durumKontrolEt() {
  durumNokta.className = "durum-nokta";
  durumPill.className = "durum-pill";
  durumMetin.textContent = "Kontrol ediliyor...";
  try {
    const res = await fetch("/health");
    const veri = await res.json();
    const saglikli = veri.durum === "healthy";
    const sinif = saglikli ? "ok" : "hata";
    durumNokta.classList.add(sinif);
    durumPill.classList.add(sinif);
    durumMetin.textContent = veri.mesaj || (saglikli ? "Aktif" : "Bağlantı yok");
    durumPill.title = durumMetin.textContent;
  } catch (e) {
    durumNokta.classList.add("hata");
    durumPill.classList.add("hata");
    durumMetin.textContent = "Sunucuya ulaşılamadı";
    durumPill.title = durumMetin.textContent;
  }
}

durumYenileBtn.addEventListener("click", durumKontrolEt);
durumKontrolEt();

/* =====================================================================
   Görsel seçimi / önizleme
   ===================================================================== */
let onizlemeUrl = null;

function boyutBicimle(bayt) {
  if (bayt < 1024) return bayt + " B";
  if (bayt < 1024 * 1024) return (bayt / 1024).toFixed(0) + " KB";
  return (bayt / (1024 * 1024)).toFixed(1) + " MB";
}

function onizlemeGoster(dosya) {
  if (!dosya) return;
  if (onizlemeUrl) URL.revokeObjectURL(onizlemeUrl);
  onizlemeUrl = URL.createObjectURL(dosya);
  onizleme.src = onizlemeUrl;
  onizleme.hidden = false;
  yuklemeBos.hidden = true;
  yuklemeAlani.classList.add("dolu");

  dosyaAd.textContent = dosya.name;
  dosyaBoyut.textContent = boyutBicimle(dosya.size);
  dosyaBilgi.hidden = false;
}

function onizlemeTemizle() {
  if (onizlemeUrl) {
    URL.revokeObjectURL(onizlemeUrl);
    onizlemeUrl = null;
  }
  gorselInput.value = "";
  onizleme.removeAttribute("src");
  onizleme.hidden = true;
  yuklemeBos.hidden = false;
  yuklemeAlani.classList.remove("dolu");
  dosyaBilgi.hidden = true;
}

gorselInput.addEventListener("change", () => {
  onizlemeGoster(gorselInput.files[0]);
});

dosyaKaldir.addEventListener("click", (e) => {
  e.preventDefault();
  onizlemeTemizle();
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

/* =====================================================================
   Teknik komut alanı
   ===================================================================== */
const SORU_LIMIT = Number(soruInput.getAttribute("maxlength")) || 600;

function sayaciGuncelle() {
  const uzunluk = soruInput.value.length;
  soruSayac.textContent = uzunluk + " / " + SORU_LIMIT;
  soruSayac.classList.toggle("dolmak-uzere", uzunluk > SORU_LIMIT * 0.9);
}

soruInput.addEventListener("input", sayaciGuncelle);
sayaciGuncelle();

oneriCipleri.forEach((cip) => {
  cip.addEventListener("click", () => {
    soruInput.value = cip.dataset.oneri || cip.textContent.trim();
    sayaciGuncelle();
    soruInput.focus();
  });
});

soruInput.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
    e.preventDefault();
    if (!gonderBtn.disabled) form.requestSubmit();
  }
});

/* =====================================================================
   Panoya kopyalama
   ===================================================================== */
async function panoyaKopyala(metin, btn, etiket) {
  if (!metin) return;
  try {
    await navigator.clipboard.writeText(metin);
  } catch (e) {
    // Güvenli olmayan bağlamlarda (http://) clipboard API engellenebilir.
    const gecici = document.createElement("textarea");
    gecici.value = metin;
    gecici.style.position = "fixed";
    gecici.style.opacity = "0";
    document.body.appendChild(gecici);
    gecici.select();
    try { document.execCommand("copy"); } catch (_) { /* sessizce geç */ }
    document.body.removeChild(gecici);
  }
  const eskiMetin = etiket.textContent;
  etiket.textContent = "Kopyalandı";
  btn.classList.add("basarili");
  setTimeout(() => {
    etiket.textContent = eskiMetin;
    btn.classList.remove("basarili");
  }, 1600);
}

cevapKopyala.addEventListener("click", () =>
  panoyaKopyala(sonucCevap.textContent, cevapKopyala, cevapKopyalaMetin)
);

teknikKopyala.addEventListener("click", () =>
  panoyaKopyala(teknikDetayMetni.textContent, teknikKopyala, teknikKopyalaMetin)
);

/* =====================================================================
   Sonuç durum yönetimi
   ===================================================================== */
function sonucDurumunuAyarla(durum, icerik) {
  sonucBos.hidden = durum !== "bos";
  sonucYukleniyor.hidden = durum !== "yukleniyor";
  sonucHata.hidden = durum !== "hata";
  sonucCevap.hidden = durum !== "cevap";
  cevapArac.hidden = durum !== "cevap";

  if (durum === "hata") sonucHata.textContent = icerik;
  if (durum === "cevap") sonucCevap.textContent = icerik;
}

/* --- Geçen süre sayacı --- */
let sayacId = null;

function sureBicimle(saniye) {
  const dk = String(Math.floor(saniye / 60)).padStart(2, "0");
  const sn = String(saniye % 60).padStart(2, "0");
  return dk + ":" + sn;
}

function sayaciBaslat() {
  const baslangic = Date.now();
  gecenSure.textContent = "00:00";
  sayacId = setInterval(() => {
    gecenSure.textContent = sureBicimle(Math.floor((Date.now() - baslangic) / 1000));
  }, 1000);
  return baslangic;
}

function sayaciDurdur() {
  if (sayacId !== null) {
    clearInterval(sayacId);
    sayacId = null;
  }
}

/* FastAPI, doğrulama hatalarında `detail` alanını bir dizi olarak döner
   (ör. istek `gorsel`/`soru` alanı olmadan gelirse). Doğrudan yazdırılırsa
   ekranda "[object Object]" görünür — okunabilir metne çeviriyoruz. */
function hataMetnineCevir(detail) {
  if (typeof detail === "string" && detail.trim() !== "") return detail;
  if (Array.isArray(detail)) {
    const satirlar = detail
      .map((d) => (d && typeof d.msg === "string" ? d.msg : null))
      .filter(Boolean);
    if (satirlar.length) return satirlar.join("\n");
  }
  return "Beklenmeyen bir hata oluştu.";
}

/* =====================================================================
   Analiz gönderimi
   ===================================================================== */
form.addEventListener("submit", async (e) => {
  e.preventDefault();

  gonderBtn.disabled = true;
  sonucDurumunuAyarla("yukleniyor");
  hattiCalistir();
  const baslangic = sayaciBaslat();

  const formData = new FormData(form);

  try {
    const res = await fetch("/analiz", { method: "POST", body: formData });
    const veri = await res.json();

    if (!res.ok) {
      sonucDurumunuAyarla("hata", hataMetnineCevir(veri.detail));
      hattiDurdur("Durduruldu — sunucu hatası");
      return;
    }

    sonucDurumunuAyarla("cevap", veri.cevap);
    teknikDetayMetni.textContent = veri.teknik_detay || "(teknik detay yok)";

    const gecenSureMetni = sureBicimle(Math.round((Date.now() - baslangic) / 1000));
    cevapSure.textContent = gecenSureMetni + " sürdü";
    cevapSure.hidden = false;
    hattiTamamla(gecenSureMetni);
  } catch (e) {
    sonucDurumunuAyarla("hata", "Sunucuya ulaşılamadı. Backend'in çalıştığından emin olun.");
    hattiDurdur("Durduruldu — sunucuya ulaşılamadı");
  } finally {
    sayaciDurdur();
    gonderBtn.disabled = false;
  }
});
