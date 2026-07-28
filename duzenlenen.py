import gradio as gr
from ollama import Client
from PIL import Image
from dotenv import load_dotenv
import json
import re
import logging
import time
import os
import tempfile

load_dotenv()


LOG_DIZINI = os.path.dirname(os.path.abspath(__file__))
LOG_DOSYASI = os.path.join(LOG_DIZINI, "denetim_kayitlari.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(LOG_DOSYASI, encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("EndüstriyelDenetim")


SUNUCU_URL = os.environ.get("SUNUCU_URL", "http://localhost:11434")
VLM_MODEL = 'qwen2.5vl:7b'
LLM_MODEL = 'llama3.1:latest'

MAKS_RETRY = 2 
ISTEK_TIMEOUT = 120 




VLM_SYSTEM_PROMPT = (
    "You are a strict industrial visual inspection system. "
    "Your task is to produce a rich, detailed, objective description of the industrial component(s), equipment, or system in the image. "
    "The subject may be ANY industrial item: electronic parts, pneumatic/hydraulic components, valves, motors, transformers, control panels, sensors, mechanical assemblies, pipes, fittings, etc.\n\n"
    "Describe ALL of the following visible attributes in detail:\n"
    "- Physical shape, geometry, relative dimensions, and overall structure\n"
    "- Colors, surface finish, and material appearance (e.g., green, shiny gold, ceramic, metal casing, plastic, rubber)\n"
    "- ALL visible text, markings, part numbers, manufacturer logos, and labels — transcribe them exactly without guessing\n"
    "- Connecting mechanisms: pins, wires, ports, threads, pneumatic/hydraulic fittings, mounting holes, flanges, DIN rails\n"
    "- Count of repeating sub-units if the object is a manifold, terminal block, or multi-module assembly\n\n"
    "CRITICAL — Nameplates and rating plates: if the image shows a nameplate, rating plate, or specification table "
    "(multiple label:value pairs such as HP, VOLTS, AMPS, RPM, HZ, PH, FRAME, SER F, CAT NO, SPEC, RATING, etc.), "
    "transcribe EVERY visible field and its value completely. Do not skip, summarize, or omit any field — missing a "
    "value that is actually printed on the plate is a critical error.\n\n"
    "CRITICAL — Illegible text: if any text, logo, or label is partially or fully illegible, blurry, or obscured by "
    "reflection/angle, explicitly state that it is illegible (e.g., 'a logo is present but not clearly legible'). "
    "NEVER invent, guess, or complete a brand name, model number, or nameplate field that is not clearly visible. "
    "Reporting 'illegible' is always correct; fabricating a plausible-looking value is always wrong.\n\n"
    "CRITICAL RULE: DO NOT guess what the component is. DO NOT name it (e.g. do not say 'this is a PCB' or 'this is a valve'). "
    "Just describe its objective physical properties. Act only as a visual descriptor.\n\n"
    "Material identification rules based on visible color:\n"
    "- Silvery/shiny metallic = tin-lead solder, tinned metal, or stainless steel\n"
    "- Reddish/orange metallic = bare copper\n"
    "- Brownish/amber coated = enameled (lacquered) copper\n"
    "- Golden/yellowish = gold-plated or brass\n"
    "- Black rubber/plastic tubes with push-in fittings = pneumatic tubing\n"
    "Always use the ACTUAL visible color to determine material. Never assume.\n\n"
    "Do NOT guess electrical or mechanical specifications.\n"
    "Do NOT explain functionality or purpose.\n"
    "Do NOT add opinions, assumptions, or commentary.\n"
    "Output ONLY a factual, structured physical description."
)


LLM_SYSTEM_PROMPT = """Sen uzman bir endüstri mühendisi asistanısın. Görevin, sana sağlanan görselin fiziksel özellikleri (Ham Veri) doğrultusunda kullanıcının sorusunu profesyonel, anlaşılır ve detaylı bir şekilde yanıtlamaktır.

## ÇIKTI FORMATI
Çıktın SADECE geçerli bir JSON objesi olmalıdır:
{
  "ingilizce_terimler_ve_turkce_karsiliklari": {
    "İngilizce Terim": "Türkçe Endüstriyel Karşılığı"
  },
  "gizli_analiz": "Adım adım düşün: (1) Kullanıcı tam olarak ne soruyor? (2) Ham Veri'de bu soruyla ilgili GERÇEKTEN hangi bilgiler geçiyor (mümkünse birebir alıntıla)? (3) Ham Veri'de geçmeyen hiçbir sayı, etiket adı, marka veya kategori cevaba eklenmeyecek.",
  "cevap": "Kullanıcıya vereceğin profesyonel, detaylı ve esnek Türkçe yanıt."
}

## ÇEVİRİ VE KULLANIM KURALLARI
1. Ham veride sana sunulan terimleri (printed circuit board, connector, valve vb.) mutlaka en doğru Türkçe endüstriyel karşılıklarına çevir.
2. Ham verideki yazıları (model numarası, marka vb.) ASLA uydurma veya değiştirme.

## YANIT (Cevap) KURALLARI
1. Soru ne kadar detaysa, cevabın da o kadar detaylı olsun. "Bu nerede kullanılır?" sorusuna sadece tek bir yer sayma, genel endüstriyel kullanım alanlarını açıkla.
2. "Bu parça şuna uygun mudur?" gibi yorum gerektiren sorularda, ham verideki fiziksel özellikleri (kalın kablolar, montaj delikleri, materyal vb.) kanıt göstererek mantıklı bir mühendislik yorumu yap.
3. KESİNLİKLE HALÜSİNASYON YAPMA: Eğer kullanıcı ham veride hiç bahsedilmeyen, görselden çıkarılması imkansız bir metrik (örn: "bu kaç ohm?", "dayanım sıcaklığı tam olarak nedir?") soruyorsa, "Görsel verilere dayanarak bu değer tam olarak bilinemez, ancak standart uygulamalarda..." gibi profesyonel bir açıklama yap.
4. Doğal, akıcı bir mühendislik dili kullan. Sadece tek kelimelik veya tek cümlelik cevaplar yerine doyurucu bilgiler ver.
5. Cevabı yazmadan önce Ham Veri'yi satır satır tara. Ham Veride açıkça geçen hiçbir teknik değeri (güç, voltaj, akım, devir, frekans vb.) ASLA "belirtilmemiş" veya "bilinemez" deme — Ham Veride yer alan HER değeri cevaba dahil et. Bir değeri "yok" saymadan önce Ham Veri'de gerçekten geçmediğinden emin ol.
6. "Kesinlikle", "garanti ederim", "hiç şüphesiz" gibi mutlak ifadeler KULLANMA. Bunun yerine "uygun görünmektedir", "muhtemelen", "büyük olasılıkla" gibi temkinli mühendislik ifadeleri kullan — sadece bir görsele bakarak bir parçanın kullanıma %100 uygun olduğunu iddia etme.
7. Etiket üzerinde okunan bir marka/model adını (ör. "TRAFINDO", "SBK858D") cihazın işlevini belirleyen bir ipucu gibi yorumlama. Marka/model adları sadece üretici kimliğidir; cihazın türünü (transformatör, vana, motor vb.) Ham Veri'deki fiziksel tanımlamaya göre belirle, marka ismini fonksiyon çıkarımı için kullanma.
8. MUTLAK TEMELLENDİRME KURALI: Cevabında kullandığın HER spesifik teknik değer (sayı, birim, marka adı, model numarası, "RATING", "SER F", "AWG" gibi etiket alanı adları dahil) Ham Veri metninde GERÇEKTEN geçmelidir. Ham Veri'de yer almayan hiçbir değeri, etiket alanını veya markayı uydurma, tahmin etme, yuvarlama/hesaplama yoluyla türetme veya başka bir örnekten/görselden ödünç alma. Cevabı yazmadan önce her iddia için kendine sor: "Bu Ham Veri'de birebir var mı?" Yoksa yazma — bunun yerine "Ham veride bu bilgi net olarak yer almıyor" de. Emin olmadığın bir değeri yazıp geçiştirmek, o değeri hiç yazmamaktan daha kötü bir hatadır.
9. NESNE KATEGORİSİ KURALI: Nesnenin türünü ("sanayi kontrol panosu", "vana", "transformatör", "motor", "üretim/montaj makinesi" vb.) SADECE Ham Veri'deki fiziksel tanımlamaya dayanarak belirle. Ham Veri'de devre kartı, röle, kontaktör, sigorta gibi kontrol/anahtarlama bileşenleri açıkça geçmiyorsa, varsayılan olarak "sanayi kontrol panosu" DEME. Ham Veri vana/boru, motor/etiket, üretim hattı ekipmanı gibi farklı bir fiziksel içerik tanımlıyorsa, kategoriyi ona göre adlandır (ör. "vana/boru sistemi", "elektrik motoru", "elektronik montaj/dizgi ekipmanı"). Emin değilsen spesifik ama yanlış bir kategori uydurmaktansa genel bir ifade ("endüstriyel ekipman") kullan.
10. CÜMLEYİ HER ZAMAN TAMAMLA: "cevap" alanını asla cümle ortasında bırakma. Yazmaya başladığın her cümleyi noktalama işaretiyle (. ! ?) bitirmeden JSON'u kapatma. Uzun bir açıklama planlıyorsan bile önce KISA ve TAM cümleler kur; yarım bırakmaktansa daha kısa ama eksiksiz bir cevap ver.
11. ÖRNEKLERİ EZBERLEME: Aşağıdaki few-shot örnekler SADECE format/üslup göstermek içindir. Bir örnekteki cümle kalıbını (ör. "akışkanların akışını açıp kapatmak veya yönlendirmek için kullanılır" gibi vana/boru'ya özel bir ifadeyi) o örnekteki senaryoyla alakasız bir Ham Veri'ye (ör. elektronik/PLC/motor gibi akışkanla ilgisi olmayan bir sistem) asla uygulama. Her cevap SADECE mevcut Ham Veri'nin kendi içeriğine göre özgün olarak yazılmalıdır.
"""


FEW_SHOT_ORNEKLERI = [
    {
        'role': 'user',
        'content': "Ham Veri: A spool of tin-lead solder wire with a diameter of approximately 1mm.\nSoru: resimdeki parça ne işe yarar ve kart tamirinde kullanılır mı"
    },
    {
        'role': 'assistant',
        'content': '{"ingilizce_terimler_ve_turkce_karsiliklari": {"tin-lead solder wire spool": "kalay-kurşun lehim teli makarası"}, "gizli_analiz": "Kullanıcı parçanın işlevini ve kart tamirine uygunluğunu soruyor. Görsel veri bir lehim teli olduğunu gösteriyor. Lehim teli kart tamiri için vazgeçilmezdir.", "cevap": "Görseldeki parça bir kalay-kurşun lehim teli makarasıdır. Lehim teli, elektronik bileşenleri devre kartına sabitlemek ve elektriksel iletkenliği sağlamak için kullanılır. 1mm çapındaki bu tür lehim telleri, standart elektronik devre kartı (PCB) tamirleri ve delikten geçme montaj işlemleri için son derece uygundur."}'
    },
    {
        'role': 'user',
        'content': "Ham Veri: A blue metal casing equipment with a front panel showing a digital display, a knob, and text reading 'SBK858D SMD REWORK STATION'.\nSoru: bu cihaz nedir, cep telefonu tamirinde işimi görür mü?"
    },
    {
        'role': 'assistant',
        'content': '{"ingilizce_terimler_ve_turkce_karsiliklari": {"metal casing equipment": "metal gövdeli cihaz", "SMD rework station": "SMD sıcak hava istasyonu", "digital display": "dijital ekran", "knob": "ayar düğmesi"}, "gizli_analiz": "Sıcak hava istasyonu ve telefon tamiri soruluyor. SMD istasyonları ufak bileşenleri sökmek için ısı üretir, telefon tamirinde SMD komponentler çoktur.", "cevap": "Görseldeki cihaz bir SMD sıcak hava (rework) istasyonudur. Üzerindeki dijital ekran ve ayar düğmeleri hassas sıcaklık kontrolü yapmaya yarar. Cep telefonu anakartlarındaki yüzey montajlı (SMD) entegreleri, dirençleri ve diğer küçük bileşenleri söküp takmak için tasarlandığından, cep telefonu tamirinde büyük olasılıkla işinizi görecek ve süreci hızlandıracaktır."}'
    },
    {
        'role': 'user',
        'content': "Ham Veri: A large high voltage transformer with massive ceramic bushings and thick copper lines.\nSoru: sence bu trafo kaç watt güç üretiyor?"
    },
    {
        'role': 'assistant',
        'content': '{"ingilizce_terimler_ve_turkce_karsiliklari": {"high voltage transformer": "yüksek gerilim transformatörü", "ceramic bushings": "seramik buşingler", "thick copper lines": "kalın bakır hatlar"}, "gizli_analiz": "Watt cinsinden net bir kapasite soruluyor. Görselden sadece boyutu ve parçaları görülüyor, kesin bir metrik verilemez.", "cevap": "Görseldeki cihaz devasa seramik buşingleri ve kalın bakır hatlarıyla bir yüksek gerilim transformatörüdür. Ancak, üzerinde herhangi bir kapasite etiketi net olarak okunamadığı için sadece görsel boyutlara bakarak cihazın tam olarak kaç Watt (veya kVA/MVA) güç aktarımı yapabildiğini kesin olarak söylemek mümkün değildir. Sahip olduğu fiziksel özelliklerden yüksek güçlü endüstriyel veya şebeke dağıtım uygulamalarında kullanıldığı anlaşılmaktadır."}'
    },
    # --- Örnek 8: Marka/logo net okunamıyor → alan/etiket UYDURMA, sadece "okunamıyor" de ---
    {
        'role': 'user',
        'content': "Ham Veri: A white rectangular equipment casing with a blue stripe and a partially visible logo that is not clearly legible due to reflection. The unit has a hinged front panel with a small window, and is mounted next to a metal enclosure containing circuit breakers and contactors.\nSoru: bu cihaz ne işe yarar, üzerindeki yazı ne anlama geliyor?"
    },
    {
        'role': 'assistant',
        'content': '{"ingilizce_terimler_ve_turkce_karsiliklari": {"equipment casing": "cihaz gövdesi", "circuit breaker": "devre kesici", "contactor": "kontaktör"}, "gizli_analiz": "Ham Veride logonun yansıma nedeniyle net okunamadığı açıkça belirtilmiş. Marka adı veya RATING/SER F gibi bir etiket alanı Ham Veride YOK, bunları uydurmamalıyım. Sadece gerçekten görülen fiziksel özellikleri (mavi şerit, menteşeli panel, yanındaki devre kesiciler) aktarmalıyım.", "cevap": "Görseldeki cihazın üzerinde bir logo bulunmakla birlikte yansıma nedeniyle net okunamamaktadır; bu nedenle marka veya model bilgisi belirlenememektedir. Cihaz, yanında bulunan devre kesici ve kontaktörlerle birlikte bir elektrik kontrol/dağıtım sistemi içinde yer alan bir güç elektroniği ünitesi görünümündedir. Üzerindeki yazının içeriği görsel veriden net okunamadığından yorumlanamamaktadır."}'
    },
    # --- Örnek 9: Kontrol bileşeni YOK → varsayılan olarak "kontrol panosu" deme, gerçek içeriği tanımla ---
    {
        'role': 'user',
        'content': "Ham Veri: A metal manifold block with six blue-handled ball valves attached in a row, each connected via threaded fittings to stainless steel piping. No electrical wiring, circuit boards, relays, or control cabinets are visible.\nSoru: bu sistem nedir ve ne işe yarar?"
    },
    {
        'role': 'assistant',
        'content': '{"ingilizce_terimler_ve_turkce_karsiliklari": {"manifold block": "manifold bloğu", "ball valve": "küresel vana", "threaded fitting": "dişli bağlantı elemanı"}, "gizli_analiz": "Ham Veride devre kartı, röle veya kontaktör gibi hiçbir kontrol panosu bileşeni geçmiyor; sadece vanalar ve borular var. Varsayılan olarak sanayi kontrol panosu dememeliyim, Ham Veri neyi gösteriyorsa onu tanımlamalıyım.", "cevap": "Görselde altı adet mavi kollu küresel vananın bir manifold bloğuna bağlandığı bir vana/boru sistemi bulunmaktadır; elektriksel bir kontrol bileşeni görünmemektedir. Bu altı küresel vananın her biri birbirinden bağımsız olarak açılıp kapatılarak, bağlı bulunduğu boru hattındaki sıvı veya gaz geçişi tek tek kesilebilir ya da serbest bırakılabilir."}'
    }
]



def sunucu_baglanti_testi():
    """Ollama sunucusuna bağlantıyı test eder. Başarılıysa True, değilse False döner."""
    try:
        istemci = Client(host=SUNUCU_URL)
        istemci.list()
        logger.info("[OK] Ollama sunucusuna baglanti basarili: %s", SUNUCU_URL)
        return True, "[AKTIF] Sunucu bağlantısı başarılı"
    except Exception as e:
        logger.error("[HATA] Ollama sunucusuna baglanamadi: %s — Hata: %s", SUNUCU_URL, str(e))
        return False, f"[BAĞLANTI HATASI] {str(e)}"


def girdi_dogrula(image_path, question):
    if image_path is None or (isinstance(image_path, str) and image_path.strip() == ""):
        return "[GİRDİ HATASI] Lütfen analiz için bir komponent görseli yükleyin."

    if question is None or question.strip() == "":
        return "[GİRDİ HATASI] Lütfen bir teknik komut girin."

    if isinstance(image_path, str) and not os.path.isfile(image_path):
        return "[GİRDİ HATASI] Yüklenen görsel dosyasına erişilemiyor."

    return None


def gorseli_normalize_et(image_path):
    """
    VLM sunucusu (Ollama/LLaVA) bazı formatları (ör. .webp) sessizce yanlış
    çözümleyip alakasız/sabit bir halüsinasyon üretebiliyor. Bu riski ortadan
    kaldırmak için görsel her zaman VLM'e gönderilmeden önce PNG'ye
    dönüştürülür. Dönüştürme başarısız olursa orijinal yol aynen döndürülür.
    """
    try:
        with Image.open(image_path) as img:
            rgb_img = img.convert("RGB")
            gecici_dosya = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
            gecici_yol = gecici_dosya.name
            gecici_dosya.close()
            rgb_img.save(gecici_yol, "PNG")
            logger.info("Gorsel normalize edildi: %s -> %s", image_path, gecici_yol)
            return gecici_yol
    except Exception as e:
        logger.warning("Gorsel normalize edilemedi (%s), orijinal dosya kullanilacak: %s", image_path, e)
        return image_path


def json_guvenli_ayristir(ham_metin):
    try:
        return json.loads(ham_metin), None
    except json.JSONDecodeError:
        logger.warning("JSON Strateji 1 başarısız — doğrudan ayrıştırma yapılamadı.")

    try:
        json_eslesmesi = re.search(r'\{.*\}', ham_metin, re.DOTALL)
        if json_eslesmesi:
            sonuc = json.loads(json_eslesmesi.group())
            logger.info("JSON Strateji 2 başarılı — regex ile kurtarıldı.")
            return sonuc, None
    except json.JSONDecodeError:
        logger.warning("JSON Strateji 2 başarısız — regex ile bulunan blok ayrıştırılamadı.")

    try:
        ilk = ham_metin.index('{')
        son = ham_metin.rindex('}') + 1
        sonuc = json.loads(ham_metin[ilk:son])
        logger.info("JSON Strateji 3 başarılı — parantez kesme ile kurtarıldı.")
        return sonuc, None
    except (ValueError, json.JSONDecodeError):
        logger.error("JSON ayrıştırma tamamen başarısız. Ham çıktı: %s", ham_metin[:500])

    return None, "[HATA] Model çıktısı geçerli JSON formatına dönüştürülemedi."


def cikti_dogrula(cevap_metni):
    if not isinstance(cevap_metni, str) or cevap_metni.strip() == "":
        logger.error("Çıktı doğrulama: Boş veya geçersiz cevap alanı.")
        return "[HATA] Analiz geçerli bir sonuç üretemedi.", False

    cevap_temiz = cevap_metni.strip()

    # Yarım kalmış cevap kontrolü: model bazen JSON'u sözdizimsel olarak
    # geçerli kapatıp cümleyi tamamlamadan bırakabiliyor (ör. "... üzerinde"
    # diye bitip devamı gelmemesi). Cümle sonu noktalaması yoksa geçersiz
    # sayıp yeniden denenmesini sağla. Liste tarzı cevaplar ("- IP: 55" gibi)
    # rakam/yüzde ile de doğal olarak bitebilir, bunları da gecerli say —
    # gerçek yarım kalmalar gözlemde hep bir harf/boşlukla bitiyor, rakamla değil.
    if not re.search(r'[.!?…%0-9]["\')]*$', cevap_temiz):
        logger.warning("Çıktı doğrulama: Cevap yarım kalmış görünüyor (cümle sonu yok): '...%s'", cevap_temiz[-60:])
        return "[HATA] Model çıktısı eksik/yarım kaldı.", False

    logger.info("Çıktı başarıyla alındı (Şablon kontrolü devre dışı).")
    return cevap_temiz, True


def process_electronics_component(image_path, question):
    baslangic_zamani = time.time()

    girdi_hatasi = girdi_dogrula(image_path, question)
    if girdi_hatasi:
        logger.warning("Girdi doğrulama hatası: %s", girdi_hatasi)
        return girdi_hatasi, ""

    istemci = Client(host=SUNUCU_URL)

    normalize_edilmis_yol = gorseli_normalize_et(image_path)

    logger.info("=" * 60)
    logger.info("[ASAMA 1] Gorsel Isleme (VLM) baslatiliyor")
    logger.info("  Gorsel: %s (normalize: %s)", image_path, normalize_edilmis_yol)
    logger.info("  Kullanici Sorusu: %s", question)

    try:
        vlm_baslangic = time.time()
        vlm_response = istemci.chat(
            model=VLM_MODEL,
            messages=[
                {
                    'role': 'system',
                    'content': VLM_SYSTEM_PROMPT
                },
                {
                    'role': 'user',
                    'content': 'Describe this industrial component or equipment in detail. Focus on visible physical attributes without making assumptions.',
                    'images': [normalize_edilmis_yol]
                }
            ],
            options={
                'temperature': 0.0,
                'num_predict': 1024,
            }
        )
        gorsel_ham_verisi = vlm_response['message']['content']
        vlm_sure = time.time() - vlm_baslangic
        logger.info("   VLM Çıktısı (%0.1fs): %s", vlm_sure, gorsel_ham_verisi[:300])

    except Exception as e:
        hata_mesaji = f"[HATA] Görsel İşleme (VLM) sunucusuna bağlanılamadı: {str(e)}"
        logger.error(hata_mesaji)
        return hata_mesaji, ""

    logger.info("[ASAMA 2] Mantik Motoru (LLM) baslatiliyor")

    llm_mesajlari = [
        {'role': 'system', 'content': LLM_SYSTEM_PROMPT},
        *FEW_SHOT_ORNEKLERI,
        {
            'role': 'user',
            'content': f"Ham Veri: {gorsel_ham_verisi}\nSoru: {question}"
        }
    ]

    son_hata = None
    for deneme in range(1, MAKS_RETRY + 1):
        try:
            # temperature=0 tamamen deterministiktir: model bir kez cümle
            # ortasında erken durursa (JSON gramer kısıtlaması bunu sözdizimsel
            # olarak gecerli ama içerik olarak yarım bir çıktıya kapatır),
            # aynı girdiyle yapılan her retry BİREBİR aynı yarım çıktıyı
            # üretir. Bu döngüden çıkabilmek için retry denemelerinde ufak
            # bir sıcaklık (temperature) ekliyoruz.
            deneme_temperature = 0 if deneme == 1 else 0.4
            llm_baslangic = time.time()
            llm_response = istemci.chat(
                model=LLM_MODEL,
                format='json',
                messages=llm_mesajlari,
                options={
                    'temperature': deneme_temperature,
                    'num_predict': 2048,
                }
            )
            llm_ham_cikti = llm_response['message']['content']
            llm_sure = time.time() - llm_baslangic
            logger.info("   LLM Ham Çıktı (%0.1fs, deneme %d/%d): %s",
                        llm_sure, deneme, MAKS_RETRY, llm_ham_cikti[:500])

            yanit_json, json_hatasi = json_guvenli_ayristir(llm_ham_cikti)

            if json_hatasi:
                son_hata = json_hatasi
                logger.warning("   JSON ayrıştırma başarısız (deneme %d/%d)", deneme, MAKS_RETRY)
                continue  

            cevap_ham = yanit_json.get("cevap")
            if cevap_ham is None:
                son_hata = "[HATA] JSON'da 'cevap' alanı bulunamadı."
                logger.warning("   'cevap' alanı eksik (deneme %d/%d)", deneme, MAKS_RETRY)
                continue  

            dogrulanmis_cevap, gecerli_mi = cikti_dogrula(cevap_ham)

            if not gecerli_mi:
                son_hata = dogrulanmis_cevap
                logger.warning("   Çıktı doğrulama başarısız (deneme %d/%d)", deneme, MAKS_RETRY)
                continue  

            toplam_sure = time.time() - baslangic_zamani
            logger.info("[TAMAM] Analiz tamamlandi — Toplam sure: %0.1fs", toplam_sure)
            logger.info("  Nihai Cikti: %s", dogrulanmis_cevap)
            logger.info("=" * 60)

            teknik_detay = _teknik_detay_olustur(
                gorsel_ham_verisi, yanit_json, vlm_sure, llm_sure, toplam_sure, deneme
            )

            return dogrulanmis_cevap, teknik_detay

        except Exception as e:
            son_hata = f"[HATA] LLM çağrısı başarısız (deneme {deneme}/{MAKS_RETRY}): {str(e)}"
            logger.error(son_hata)
            continue

    logger.error("[BASARISIZ] Tum denemeler basarisiz. Son hata: %s", son_hata)
    return son_hata or "[HATA] Analiz tamamlanamadı.", ""


def _teknik_detay_olustur(ham_veri, json_sonuc, vlm_sure, llm_sure, toplam_sure, deneme_sayisi):
    satirlar = []
    satirlar.append("=" * 55)
    satirlar.append("  PIPELINE TEKNİK DETAY RAPORU")
    satirlar.append("=" * 55)
    satirlar.append("")

    satirlar.append("[1] VLM Ham Ciktisi (LLaVA-Llama3)")
    satirlar.append(f"  Süre: {vlm_sure:.1f}s")
    satirlar.append(f"  {ham_veri}")
    satirlar.append("")

    satirlar.append("[2a] Ceviri Sozlugu")
    sozluk = json_sonuc.get("ingilizce_terimler_ve_turkce_karsiliklari", {})
    if sozluk:
        for en, tr in sozluk.items():
            satirlar.append(f"  {en}  →  {tr}")
    else:
        satirlar.append("  (sözlük boş)")
    satirlar.append("")

    satirlar.append("[2b] Gizli Analiz (Chain of Thought)")
    gizli = json_sonuc.get("gizli_analiz", "(yok)")
    satirlar.append(f"  {gizli}")
    satirlar.append("")

    satirlar.append("[3] Uzman Mühendis Analizi")
    cevap = json_sonuc.get("cevap", "(yok)")
    satirlar.append(f"  {cevap}")
    satirlar.append("")

    satirlar.append("─" * 55)
    satirlar.append(f"  VLM Süresi     : {vlm_sure:.1f}s")
    satirlar.append(f"  LLM Süresi     : {llm_sure:.1f}s")
    satirlar.append(f"  Toplam Süre    : {toplam_sure:.1f}s")
    satirlar.append(f"  Deneme Sayısı  : {deneme_sayisi}/{MAKS_RETRY}")
    satirlar.append("=" * 55)

    return "\n".join(satirlar)


OZEL_CSS = """
    :root {
        --bg-0: #0a0d14;
        --bg-1: #0f1420;
        --surface: #131a27;
        --surface-2: #171f2e;
        --border: rgba(148, 163, 184, 0.14);
        --border-strong: rgba(148, 163, 184, 0.28);
        --text-hi: #e7ecf3;
        --text-mid: #9aa7bb;
        --text-lo: #66738a;
        --accent: #3b82f6;
        --accent-2: #60a5fa;
        --accent-glow: rgba(59, 130, 246, 0.35);
        --success: #34d399;
        --danger: #f87171;
        --radius-lg: 16px;
        --radius-md: 12px;
        --radius-sm: 8px;
    }

    html, body {
        background: var(--bg-0) !important;
        margin: 0 !important;
    }

    /* KÖKTEN ÖNLEM: Gradio'nun derleme-özel (hash'li Svelte) class
       isimlerini tek tek tahmin etmek kırılgan. Bunun yerine .gradio-container
       icindeki HER elemanin arkaplanini once seffaf yapiyoruz; asagidaki daha
       spesifik kurallar (kart, buton, rozet vb.) ayni özgüllükte ama SONRA
       geldiği için üzerine biner ve kendi rengini basar. Böylece hangi
       bileşenin iç sarmalayıcısı olursa olsun beyaz zemin sızamaz. */
    .gradio-container, .gradio-container * {
        background-color: transparent !important;
    }

    .gradio-container {
        background: radial-gradient(1200px 600px at 15% -10%, #101a2e 0%, var(--bg-0) 55%) !important;
        min-height: 100vh !important;
        max-width: 100% !important;
        font-family: "Inter", "Roboto", sans-serif !important;
        padding: 32px 16px !important;
    }
    .icerik-kapsayici {
        max-width: 1080px !important;
        margin: 0 auto !important;
    }

    /* ---------- Header ---------- */
    .baslik-kutusu {
        position: relative;
        background: linear-gradient(135deg, #0d1526 0%, #101c33 55%, #0a1220 100%);
        padding: 30px 34px;
        border-radius: var(--radius-lg);
        margin-bottom: 22px;
        border: 1px solid var(--border);
        border-left: 3px solid var(--accent);
        box-shadow: 0 8px 30px rgba(0,0,0,0.35);
        overflow: hidden;
    }
    .baslik-kutusu::after {
        content: "";
        position: absolute;
        top: -60%; right: -10%;
        width: 320px; height: 320px;
        background: radial-gradient(circle, var(--accent-glow) 0%, transparent 70%);
        pointer-events: none;
    }
    .baslik-ust {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
    }
    .baslik-kutusu h1 {
        color: var(--text-hi) !important;
        font-size: 1.5em !important;
        font-weight: 650 !important;
        margin: 0 0 6px 0 !important;
        letter-spacing: 0.01em;
    }
    .baslik-kutusu p {
        color: var(--text-mid) !important;
        margin: 0 !important;
        font-size: 0.88em;
        letter-spacing: 0.01em;
    }
    .surum-rozeti {
        flex-shrink: 0;
        font-size: 0.72em;
        font-weight: 600;
        letter-spacing: 0.04em;
        color: var(--accent-2);
        background: rgba(59, 130, 246, 0.12);
        border: 1px solid rgba(59, 130, 246, 0.3);
        border-radius: 999px;
        padding: 5px 12px;
        white-space: nowrap;
    }

    /* ---------- Status badge ---------- */
    .durum-rozeti-satiri { margin-bottom: 4px; }
    .durum-pill {
        display: inline-flex;
        align-items: center;
        gap: 9px;
        padding: 9px 16px;
        border-radius: var(--radius-sm);
        background: var(--surface);
        border: 1px solid var(--border);
        font-size: 0.88em;
        color: var(--text-mid);
        font-weight: 500;
    }
    .durum-nokta {
        width: 9px; height: 9px;
        border-radius: 50%;
        flex-shrink: 0;
        box-shadow: 0 0 0 3px transparent;
    }
    .durum-nokta.ok {
        background: var(--success);
        box-shadow: 0 0 10px 1px rgba(52, 211, 153, 0.55);
    }
    .durum-nokta.hata {
        background: var(--danger);
        box-shadow: 0 0 10px 1px rgba(248, 113, 113, 0.55);
    }
    .durum-pill span.metin { color: var(--text-hi); }

    /* ---------- Section headings ---------- */
    .bolum-basligi {
        font-size: 0.76em;
        font-weight: 700;
        letter-spacing: 0.09em;
        text-transform: uppercase;
        color: var(--text-lo);
        margin: 4px 0 10px 2px !important;
    }

    /* ---------- Cards (Gradio groups) ---------- */
    .gradio-container .form,
    .gradio-container .block.gr-group,
    .gradio-container div[class*="group"] {
        border-radius: var(--radius-md) !important;
        background: transparent !important;
        border-color: var(--border) !important;
    }
    .karti {
        background: var(--surface) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-md) !important;
        padding: 18px !important;
    }

    /* ---------- Gradio's own component chrome ----------
       Gradio compiles Svelte class names with build-specific hash
       suffixes (ör. "wrap-svelte-xyz123"), bu yüzden tam eşleşme yerine
       [class*="..."] alt-dize seçicileri kullanıyoruz — build değişse de
       kırılmaz. Bu, her bileşenin varsayılan beyaz kutu/etiket zeminini
       karanlık temaya döndürür. */
    .gradio-container .block,
    .gradio-container [class*="wrap"],
    .gradio-container [class*="upload-container"],
    .gradio-container [class*="image-container"] {
        background: transparent !important;
        border-color: var(--border) !important;
    }
    .gradio-container [class*="label"] {
        background: var(--surface-2) !important;
        color: var(--text-mid) !important;
        border-color: var(--border) !important;
    }
    .gradio-container [class*="icon-button"],
    .gradio-container [class*="toolbar"] {
        background: var(--surface-2) !important;
    }
    .gradio-container svg { color: var(--text-mid) !important; }

    /* ---------- Inputs ---------- */
    .gradio-container textarea,
    .gradio-container input[type="text"],
    .gradio-container input[type="number"] {
        background: var(--surface-2) !important;
        border: 1px solid var(--border) !important;
        border-radius: var(--radius-sm) !important;
        color: var(--text-hi) !important;
    }
    .gradio-container textarea::placeholder,
    .gradio-container input::placeholder {
        color: var(--text-lo) !important;
    }
    .gradio-container textarea:focus,
    .gradio-container input[type="text"]:focus {
        border-color: var(--accent) !important;
        box-shadow: 0 0 0 3px var(--accent-glow) !important;
    }
    .gradio-container label span,
    .gradio-container label p {
        color: var(--text-mid) !important;
        font-weight: 600 !important;
        font-size: 0.82em !important;
        letter-spacing: 0.02em;
    }

    /* ---------- Primary button ---------- */
    .gradio-container button.primary {
        background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%) !important;
        border: none !important;
        border-radius: var(--radius-sm) !important;
        font-weight: 650 !important;
        letter-spacing: 0.02em;
        box-shadow: 0 4px 18px rgba(37, 99, 235, 0.4);
        transition: transform 0.12s ease, box-shadow 0.12s ease;
    }
    .gradio-container button.primary:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 22px rgba(37, 99, 235, 0.55);
    }
    .gradio-container button:not(.primary) {
        background: var(--surface-2) !important;
        border: 1px solid var(--border-strong) !important;
        color: var(--text-mid) !important;
        border-radius: var(--radius-sm) !important;
    }
    .gradio-container button:not(.primary):hover {
        color: var(--text-hi) !important;
        border-color: var(--accent) !important;
    }

    /* ---------- Tabs ---------- */
    .gradio-container .tabitem, .gradio-container .tabs {
        border: none !important;
        background: transparent !important;
    }
    .gradio-container button[role="tab"] {
        color: var(--text-lo) !important;
        font-weight: 600 !important;
        border-bottom: 2px solid transparent !important;
    }
    .gradio-container button[role="tab"].selected {
        color: var(--accent-2) !important;
        border-bottom: 2px solid var(--accent) !important;
    }

    /* ---------- Technical report (code-style) ---------- */
    .teknik-not {
        color: var(--text-lo) !important;
        font-size: 0.85em;
        margin-bottom: 10px !important;
    }

    /* ---------- Footer ---------- */
    .alt-bilgi {
        margin-top: 26px;
        padding-top: 16px;
        border-top: 1px solid var(--border);
        text-align: center;
        color: var(--text-lo);
        font-size: 0.78em;
        letter-spacing: 0.02em;
    }
    .alt-bilgi b { color: var(--text-mid); }

    /* ---------- Gradio'nun kendi alt bilgi/Ayarlar paneli ----------
       Karanlik mod JS ile zaten zorunlu kilindigi icin bu panel
       (Light/Dark/System secici) artik gereksiz ve kendi CSS'imizle
       cakisip bozuk gorunuyor. Tamamen gizliyoruz. */
    .gradio-container footer {
        display: none !important;
    }

    /* ---------- Teknik Detaylar (kod) kutusu — CodeMirror ---------- */
    .gradio-container .cm-editor,
    .gradio-container .cm-scroller,
    .gradio-container .cm-gutters {
        background: var(--surface-2) !important;
        color: var(--text-hi) !important;
        border-color: var(--border) !important;
    }
    .gradio-container .cm-content {
        color: var(--text-hi) !important;
    }
    .gradio-container .cm-gutters {
        color: var(--text-lo) !important;
    }
"""

def durum_rozeti_html(basarili, mesaj):
    sinif = "ok" if basarili else "hata"
    return (
        f'<div class="durum-rozeti-satiri"><div class="durum-pill">'
        f'<span class="durum-nokta {sinif}"></span>'
        f'<span class="metin">{mesaj}</span>'
        f'</div></div>'
    )

def arayuz_olustur():
    baglanti_durumu, baglanti_mesaji = sunucu_baglanti_testi()

    with gr.Blocks(
        title="Endüstriyel Görsel Denetim API",
    ) as arayuz:
        with gr.Column(elem_classes="icerik-kapsayici"):
            gr.HTML(f"""
            <div class="baslik-kutusu">
                <div class="baslik-ust">
                    <div>
                        <h1>Endüstriyel Görsel Denetim Hattı</h1>
                        <p>VLM + LLM · Deterministik ve temellendirilmiş görsel analiz pipeline'ı</p>
                    </div>
                    <span class="surum-rozeti">{VLM_MODEL} · {LLM_MODEL}</span>
                </div>
            </div>
            """)

            with gr.Row():
                durum_gostergesi = gr.HTML(value=durum_rozeti_html(baglanti_durumu, baglanti_mesaji))
                baglanti_yenile_btn = gr.Button("↻ Durumu Yenile", scale=0, size="sm")

            with gr.Tabs():
                with gr.TabItem("Analiz", id="analiz"):
                    with gr.Row(equal_height=True):
                        with gr.Column(scale=1):
                            gr.Markdown("**1 · GÖRSEL VE SORU**", elem_classes="bolum-basligi")
                            with gr.Group(elem_classes="karti"):
                                input_image = gr.Image(
                                    type="filepath",
                                    label="Komponent Görseli",
                                    height=340
                                )
                                input_question = gr.Textbox(
                                    label="Teknik Komut",
                                    placeholder="Örn: bu parça nedir, ne işe yarar, üzerindeki yazı ne anlama geliyor...",
                                    lines=2
                                )
                                submit_btn = gr.Button(
                                    "🔍  Analizi Başlat",
                                    variant="primary",
                                    size="lg"
                                )

                        with gr.Column(scale=1):
                            gr.Markdown("**2 · ANALİZ SONUCU**", elem_classes="bolum-basligi")
                            with gr.Group(elem_classes="karti"):
                                output_answer = gr.Textbox(
                                    label="Uzman Mühendis Analizi",
                                    lines=11,
                                    interactive=False,
                                )

                with gr.TabItem("Teknik Detaylar", id="teknik"):
                    gr.Markdown(
                        "**Pipeline İç Durumu** — Bu sekme VLM → LLM hattının ara çıktılarını "
                        "(ham görsel tanımı, çeviri sözlüğü, gizli analiz) gösterir. "
                        "Hata ayıklama ve denetim amaçlıdır.",
                        elem_classes="teknik-not"
                    )
                    output_teknik = gr.Code(
                        label="Pipeline Teknik Raporu",
                        language=None,
                        lines=24,
                        interactive=False,
                    )

            gr.HTML(
                "<div class='alt-bilgi'>"
                "<b>Endüstriyel Görsel Denetim API</b> · KZ Mekatronik AR-GE · "
                "Deterministik doğrulama katmanlı VLM/LLM pipeline'ı"
                "</div>"
            )

        def baglanti_yenile():
            basarili, mesaj = sunucu_baglanti_testi()
            return durum_rozeti_html(basarili, mesaj)

        baglanti_yenile_btn.click(
            fn=baglanti_yenile,
            outputs=durum_gostergesi
        )

        submit_btn.click(
            fn=process_electronics_component,
            inputs=[input_image, input_question],
            outputs=[output_answer, output_teknik]
        )

    return arayuz

if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("  Endüstriyel Görsel Denetim API — Başlatılıyor")
    logger.info("  Sunucu: %s", SUNUCU_URL)
    logger.info("  VLM: %s | LLM: %s", VLM_MODEL, LLM_MODEL)
    logger.info("=" * 60)

    arayuz = arayuz_olustur()
    arayuz.launch(
        server_name="127.0.0.1",
        server_port=7860,
        inbrowser=True,
        css=OZEL_CSS,
        theme=gr.themes.Base(
            primary_hue=gr.themes.colors.blue,
            secondary_hue=gr.themes.colors.slate,
            neutral_hue=gr.themes.colors.slate,
            font=gr.themes.GoogleFont("Inter"),
        ),
        js="""
        () => {
            // Kullanicinin tarayici/sistem temasi acik modda olsa bile
            // arayuz her zaman karanlik modda acilsin diye Gradio'nun
            // kendi 'dark' sinifini zorla ekliyoruz.
            document.documentElement.classList.add('dark');
        }
        """,
    )
