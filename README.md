# Euro Intern Radar

<!--
GİRİŞ (en sona yaz). 2-3 cümle, okuyucu sadece bunu okuyup çıksa bile projeyi anlamalı:
  1. Ne yapıyor? (hangi kaynaktan, ne tür ilanları, nereye)
  2. Kimin işine yarıyor / hangi problemi çözüyor?
  3. Şu an çalışıyor mu? (otomatik, kaç saatte bir)
Teknoloji listesi buraya değil, Architecture'a.
-->

**Live dashboard:** <!-- Streamlit linki -->

## Architecture

**v1 pipeline:**

```
Arbeitnow API  →  data/raw/*.json  →  Neon Postgres (raw_jobs)
                                          ↓
                                    staged_jobs (view)
                                          ↓
                                    jobs (temiz + dedup)
                                          ↓
                              Streamlit Cloud  ←  GitHub Actions cron
```



<!--
Altına her katman için TEK cümle. Kalıp: "X does Y, so that Z."
"so that" kısmı kararı gösterir. Cevaplar KARARLAR.md'de:
  - Arbeitnow API -> data/raw/*.json   : neden önce dosyaya yazılıyor?
  - raw_jobs                           : payload neden olduğu gibi saklanıyor? (004)
  - staged_jobs                        : neden tablo değil view? (006)
  - jobs                               : filtre + dedup + lifecycle, dedup neden content_hash? (011, 012, 018)
  - Streamlit                          : neyi gösteriyor, neden is_active varsayılan?
  - GitHub Actions                     : ne zaman çalışıyor (detay Schedule bölümünde)
Tablo ya da madde listesi, hangisi rahatsa.
-->

## Design decisions

<!--
3-5 madde, her biri 1-2 cümle. Mülakatçının "neden X kullanmadın?" sorusuna yazılı cevap.
Adaylar:
  - Neden Airflow / dbt yok (001)
  - Neden Neon, neden Docker yok (003)
  - Kıdem filtresi pipeline'da, alan ve ülke filtresi okuma anında (008, 010)
  - Silme yok, soft delete (012) ve is_active "kapandı" değil "son çekimde yok" demek (013)
Her maddede hem seçimi hem bedelini söyle. Bedeli söylemek seçimi savunmaktan güçlü.
-->

Full decision log with context and trade-offs: [docs/decisions.md](docs/decisions.md)

## Schedule

<!--
2-3 cümle:
  - Kaç saatte bir, hangi saat diliminde?
  - Neden 8 saat? (bir API çağrısı ~13-18 saatlik pencere veriyor)
  - Yeterli olduğunu nasıl ölçüyorsun? (Updated > 0)
Detay için 017'ye link.
-->

## Known limitations

<!--
Madde listesi, her madde: sınır + sonucu. NEXT.md'deki üç madde:
  - Tek sayfa çekiliyor, geçmiş geri doldurulamıyor
  - Streamlit 12 saat trafiksiz kalınca uyuyor
  - Neon compute 5 dk sonra uyuyor, ilk sorgu yavaş
Ek adaylar (istersen):
  - Dedup sadece biçim farkını yakalıyor, farklı yazımı değil (011)
  - Bir çalışma tamamen yeni sayfa çekerse kimse fark etmez, izleme yok (017)
-->

## Running locally

<!--
Numaralı adımlar, her adımda komut ``` blok içinde:
  1. Klonla, requirements.txt kur (Python sürümü?)
  2. .env.example -> .env, DATABASE_URL'i doldur (Neon ya da herhangi bir Postgres)
  3. sql/001 -> 004'ü sırayla çalıştır (hangi scriptle?)
  4. Hattı çalıştır: pipeline.yml'deki üç komutun aynısı
  5. Streamlit'i başlat
Uyarı: komutlar repo kökünden çalıştırılmalı.
Kendi bilgisayarında sıfırdan dene; çalışmayan adım README'de de çalışmaz.
-->
