# Arbeitnow API — doğrulanmış şema

Kaynak: `https://www.arbeitnow.com/api/job-board-api`
Doğrulama dosyası: `data/raw/arbeitnow_2026-08-17.json`
Doğrulama betiği: `src/seeking_the_json.py` (repo kökünden çalıştır, glob CWD'ye göre)
Örnek payload: `samples/arbeitnow_sample.json` (2 kayıt: biri normal, biri `job_types` anomalisi)
Tarih: 2026-08-27

> **27 Eylül güncellemesi:** aynı endpoint'ten ikinci çekim (`arbeitnow_2026-09-27.json`) iki değeri değiştirdi.
> Sayfa başına kayıt **325** (17 Ağu'da 175), tek sayfanın penceresi **14 saat** (17 Ağu'da ≈ 18).
> `links` bloğu değişmedi (`next` = `?page=2`, `last` = `null`). Aşağıdaki sayılar 17 Ağustos dosyasına ait; alan yapısı ve tuzaklar için hâlâ geçerli.

## Zarf (üst seviye)

Cevap **sözlük**, liste değil. 3 anahtar:

| anahtar | tip  | içerik |
|---------|------|--------|
| `data`  | list | ilanlar — 175 kayıt |
| `links` | dict | `first`, `last`, `prev`, `next` |
| `meta`  | dict | `current_page`, `current_page_url`, `from`, `path`, `per_page`, `to`, `terms`, `info` |

Notlar:
- `meta` değerleri karışık tipte: `current_page`, `from`, `per_page`, `to` **int**; `current_page_url`, `path`, `terms`, `info` **str**.
- Sayfa başına kayıt **175**, 100 değil. Bu değer API tarafından belirleniyor, sabit varsayılmamalı.
- `links.last` = `null` → toplam sayfa sayısı bilinmiyor. Sayfalama `links.next` null olana ya da `data` boşalana kadar sürmeli.
- `meta.info`: ilanlar saatte bir güncelleniyor, `created_at` azalan sırada.

## İlan kaydı — 10 alan, 175/175 kayıtta mevcut

| alan | tip | boş | not |
|------|-----|-----|-----|
| `slug` | str | 0 | **175/175 benzersiz**, max 116 karakter |
| `company_name` | str | 0 | 101 benzersiz |
| `title` | str | 0 | |
| `description` | str | 0 | **HTML** gövde |
| `remote` | bool | 0 | |
| `url` | str | 0 | 175/175 benzersiz, max 188 karakter |
| `tags` | list[str] | 6 | serbest metin |
| `job_types` | list[str] | 102 | **tip anomalisi var**, aşağıya bak |
| `location` | str | 13 | serbest metin, biçim tutarsız |
| `created_at` | int | 0 | **unix epoch, saniye, UTC** |

Sayısal `id` alanı **yok**.

## Tasarım kararları

**`source_id` = `slug`.** Tek benzersiz ve kısa alan. `url` de benzersiz ama 188 karaktere
kadar çıkıyor ve domain değişimine açık — **aynı cevapta iki domain birden görüldü**:
`arbeitnow.com/jobs/...` ve `arbeitnow.co.uk/jobs/...` (bkz. `samples/arbeitnow_sample.json`).
`url` kimlik olarak kullanılsaydı domain değişen ilan ikinci kez eklenirdi.
`slug` sonundaki sayı (`...-cologne-231091`)
Arbeitnow'un dahili id'si gibi görünüyor ama bu doğrulanmadı — ayrıştırmayıp slug'ı
olduğu gibi kullan.

**`created_at` epoch.** Postgres tarafında `to_timestamp((payload->>'created_at')::bigint)`.
Örnek dosyada aralık: `1786917367` → 2026-08-16T21:56:07Z ile `1786978829` → 2026-08-17T15:00:29Z.

**Tek sayfa ≈ 18 saatlik pencere.** Bir çağrı sadece en yeni ilanları veriyor. Yani
cron ile birikim + `(source, source_id)` üzerinde dedup doğru tasarım; tarihsel geri
doldurma sayfalama gerektirir.

## Tuzaklar

1. **`job_types` her zaman liste değil.** 174 kayıtta `list`, 1 kayıtta `dict`:
   `index 133`, `slug=product-business-analyst-london-29946`, değer `{"1": "entry"}`.
   `staged_jobs` view'ında jsonb dizi işlemi yapılacaksa
   `jsonb_typeof(payload->'job_types') = 'array'` ile korunmalı.

2. **`job_types` 102/175 kayıtta boş** ve değerler karışık dilde/serbest metin:
   `berufserfahren`, `Full Time`, `Working student`, `Student`, `hilfstätigkeit / student`.
   Staj/Werkstudent filtresi buna tek başına dayanamaz — `title`/`description` üzerinde
   metin araması da gerekir.

3. **`location` normalize değil.** Aynı şehir farklı biçimlerde: `Berlin`,
   `Berlin, Berlin`, `Berlin, Berlin, Deutschland`, `Berlin, Berlin, Germany`.
   Çok şehirli kayıt `;` ile ayrılıyor: `Berlin, Berlin; München, Bavaria`.
   13 kayıtta boş. Şehir/ülke ayrıştırma temizleme katmanına ait.

4. **`description` HTML.** Arama için düz metne indirgenmeli.

5. Konsolda görünen bozuk karakterler (`M�nchen`) Windows kod sayfası kaynaklı;
   dosyanın kendisi UTF-8 ve sağlam.
