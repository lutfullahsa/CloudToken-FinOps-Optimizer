# CloudToken FinOps Optimizer
[![CI Pipeline](https://shields.io)](#)
[![Python](https://shields.io)](#)
[![Docker](https://shields.io)](#)

🎥 **75s Live Walkthrough (Loom Demo):** `[https://www.loom.com/share/ae19c899840c4ab1994d0f93486d6cfd]`

**Cloud spend optimization for SQL workloads and LLM applications.**

CloudToken FinOps Optimizer is a bilingual (English/Turkish) demonstration platform for estimating cloud query costs, identifying SQL anti-patterns, and routing LLM workloads toward more cost-effective models. It combines a FastAPI service, a Streamlit dashboard, and a PostgreSQL schema for tenant-aware FinOps data.

## Architecture and capabilities

- **Zero-Trust PII masking:** SQL literal values are masked before they are shown as analysis output. AST-based masking has a conservative regex fallback when SQL cannot be parsed. A deterministic SHA-256 fingerprint is produced from the masked, normalized SQL. Treat this as a data-minimization feature, not a replacement for access controls or data-classification policies.
- **`sqlglot` AST cost optimization:** Parses SQL in the selected dialect, detects `SELECT *`, missing partition filters, unnecessary cross joins, and unused CTEs, and applies conservative AST optimization. Cost estimates are based on the configured scan size and estimated byte-reduction ratio; they are estimates, not cloud-provider billing measurements.
- **Sub-15ms Smart LLM Model Router:** Uses prompt features, token counts, model pricing, pinning, and semantic-cache similarity to make an in-process routing decision without calling an LLM provider. The router is designed for sub-15ms decision-making; actual latency depends on the runtime and should be benchmarked in the target environment.
- **PostgreSQL RLS multi-tenancy:** `backend/app/db/schema.sql` defines tenant-aware tables and row-level security policies using the transaction-local `app.current_tenant_id` setting. The async session helper sets that value for a tenant-scoped transaction. The current analysis endpoints do not persist requests to PostgreSQL.
- **Bilingual i18n:** The dashboard and rule messages support English and Turkish. Select the language in the Streamlit sidebar.

## Request flow

```mermaid
graph TD
    User[User] --> UI[Streamlit Dashboard]
    UI -->|SQL analysis| API[FastAPI Service]
    UI -->|LLM routing| API
    API --> Optimizer[sqlglot AST Optimizer]
    API --> Router[Smart Model Router]
    Optimizer --> Masker[PII Masking and Fingerprinting]
    API --> I18n[English and Turkish Rule Messages]
    API -. tenant-scoped persistence foundation .-> DB[(PostgreSQL 16)]
    DB --> Schema[Schema and RLS Policies]
    CI[GitHub Actions] --> Tests[pytest]
```

## Run with Docker Compose

Docker Compose starts PostgreSQL, the FastAPI backend, and the Streamlit frontend:

```bash
cp .env.example .env
docker compose up --build
```

On Windows PowerShell, copy the example with:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

- Dashboard: <http://localhost:8501>
- FastAPI Swagger UI: <http://localhost:8000/docs>
- API health check: <http://localhost:8000/health>

The PostgreSQL schema is mounted as `/docker-entrypoint-initdb.d/01_schema.sql`; PostgreSQL runs it when initializing a new, empty data directory. Compose persists database files in the `postgres_data` volume.

The example credentials are for local development only. Replace them and use managed secrets before deploying anywhere shared or public. In the dashboard sidebar, use `http://backend:8000/api/v1` as the API URL when running inside Compose; the default UI value is `http://localhost:8000/api/v1`. If the configured API cannot be reached, the dashboard automatically uses its local demo engines.

## Run locally

Use Python 3.12. Create and activate a virtual environment, then install the project dependencies:

```bash
python -m venv .venv
```

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .venv\Scripts\Activate.ps1
```

```bash
python -m pip install -r requirements.txt
```

Start the backend and frontend in separate terminals from the project root:

```bash
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

```bash
streamlit run frontend/dashboard.py --server.port 8501 --server.address 0.0.0.0
```

Run the test suite with:

```bash
python -m pytest -v
```

The SQL analysis and model-routing endpoints are available at `POST /api/v1/analyze/sql` and `POST /api/v1/route/llm`. Swagger documentation is available at <http://localhost:8000/docs>. PostgreSQL is not required for the current in-memory analysis endpoints; the schema and tenant-session helper provide the database foundation.

## Contributing

- Use [Conventional Commits](https://www.conventionalcommits.org/), for example `feat(router): add semantic cache routing` or `fix(sql): preserve dialect during rewrite`.
- Run `python -m pytest -v` before submitting a pull request.
- Keep secrets out of source control; use environment variables or a secret manager.

---

# CloudToken FinOps Optimizer (Türkçe)

**SQL iş yükleri ve LLM uygulamaları için bulut maliyeti optimizasyonu.**

CloudToken FinOps Optimizer; bulut sorgu maliyetlerini tahmin etmek, SQL anti-pattern'lerini tespit etmek ve LLM iş yüklerini daha uygun maliyetli modellere yönlendirmek için geliştirilmiş, Türkçe ve İngilizce destekli bir demo platformudur. FastAPI servisini, Streamlit kontrol panelini ve kiracı kapsamlı FinOps verileri için PostgreSQL şemasını bir araya getirir.

## Mimari ve temel özellikler

- **Zero-Trust PII maskeleme:** SQL sabit değerleri analiz çıktısı olarak gösterilmeden önce maskelenir. SQL ayrıştırılamadığında AST tabanlı maskeleme, koruyucu bir regex yedeğine sahiptir. Maskelenmiş ve normalize edilmiş SQL üzerinden deterministik SHA-256 parmak izi üretilir. Bu özellik veri minimizasyonu sağlar; erişim kontrolünün veya veri sınıflandırma politikalarının yerine geçmez.
- **`sqlglot` AST maliyet optimizasyonu:** Seçilen SQL diyalektini ayrıştırır; `SELECT *`, eksik partition filtresi, gereksiz cross join ve kullanılmayan CTE tespitleri yapar; AST üzerinde korumacı optimizasyon uygular. Maliyet, seçilen tarama boyutu ve tahmini byte azaltma oranıyla hesaplanır; gerçek bulut sağlayıcısı fatura ölçümü değildir.
- **15 ms altı hedefli Akıllı LLM Model Yönlendirici:** Prompt özelliklerini, token sayılarını, model tarifelerini, sabitleme seçeneğini ve semantik önbellek benzerliğini kullanarak harici LLM çağrısı yapmadan süreç içinde yönlendirme kararı verir. Yönlendirici 15 ms altı karar süresi hedefiyle tasarlanmıştır; gerçek gecikme çalışma ortamına bağlıdır ve hedef ortamda ölçülmelidir.
- **PostgreSQL RLS çok kiracılı mimari:** `backend/app/db/schema.sql`, kiracı kapsamlı tabloları ve transaction-local `app.current_tenant_id` ayarını kullanan satır düzeyi güvenlik (RLS) politikalarını tanımlar. Asenkron oturum yardımcısı bu değeri kiracıya özel transaction için ayarlar. Mevcut analiz endpoint'leri istekleri PostgreSQL'e kaydetmez.
- **Çift dilli i18n:** Kontrol paneli ve kural mesajları Türkçe ve İngilizceyi destekler. Dili Streamlit sol kenar çubuğundan seçebilirsiniz.

## İstek akışı

```mermaid
graph TD
    User[Kullanıcı] --> UI[Streamlit Kontrol Paneli]
    UI -->|SQL analizi| API[FastAPI Servisi]
    UI -->|LLM yönlendirme| API
    API --> Optimizer[sqlglot AST Optimizasyonu]
    API --> Router[Akıllı Model Yönlendirici]
    Optimizer --> Masker[PII Maskeleme ve Parmak İzi]
    API --> I18n[Türkçe ve İngilizce Kural Mesajları]
    API -. kiracı kapsamlı kalıcı depolama temeli .-> DB[(PostgreSQL 16)]
    DB --> Schema[Şema ve RLS Politikaları]
    CI[GitHub Actions] --> Tests[pytest]
```

## Docker Compose ile çalıştırma

Docker Compose PostgreSQL, FastAPI backend'i ve Streamlit frontend'ini başlatır:

```bash
cp .env.example .env
docker compose up --build
```

Windows PowerShell'de örnek ortam dosyasını kopyalayın:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

- Kontrol paneli: <http://localhost:8501>
- FastAPI Swagger arayüzü: <http://localhost:8000/docs>
- API sağlık kontrolü: <http://localhost:8000/health>

PostgreSQL şeması `/docker-entrypoint-initdb.d/01_schema.sql` konumuna bağlanır ve PostgreSQL yalnızca yeni, boş bir veri dizinini başlatırken bu dosyayı çalıştırır. Compose veritabanı dosyalarını `postgres_data` volume'unda saklar.

Örnek kimlik bilgileri yalnızca yerel geliştirme içindir. Ortak veya herkese açık bir ortama dağıtmadan önce bunları değiştirin ve yönetilen sırlar kullanın. Compose içinde çalışırken kontrol panelinin sol kenar çubuğundaki API adresini `http://backend:8000/api/v1` olarak ayarlayın; arayüzün varsayılan adresi `http://localhost:8000/api/v1` şeklindedir. Ayarlanan API'ye ulaşılamazsa panel otomatik olarak yerel demo motorlarını kullanır.

## Yerel çalıştırma

Python 3.12 kullanın. Sanal ortam oluşturup etkinleştirin ve proje bağımlılıklarını yükleyin:

```bash
python -m venv .venv
```

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .venv\Scripts\Activate.ps1
```

```bash
python -m pip install -r requirements.txt
```

Proje kök dizininde, ayrı terminallerde backend ve frontend'i başlatın:

```bash
uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
```

```bash
streamlit run frontend/dashboard.py --server.port 8501 --server.address 0.0.0.0
```

Test paketini çalıştırın:

```bash
python -m pytest -v
```

SQL analiz ve model yönlendirme endpoint'leri `POST /api/v1/analyze/sql` ve `POST /api/v1/route/llm` adreslerindedir. Swagger dokümantasyonu <http://localhost:8000/docs> adresinde kullanılabilir. Mevcut bellek içi analiz endpoint'leri için PostgreSQL zorunlu değildir; şema ve kiracı oturum yardımcısı veritabanı temelini sağlar.

## Katkıda bulunma

- [Conventional Commits](https://www.conventionalcommits.org/) standardını kullanın. Örnek: `feat(router): add semantic cache routing` veya `fix(sql): preserve dialect during rewrite`.
- Pull request açmadan önce `python -m pytest -v` komutunu çalıştırın.
- Gizli bilgileri kaynak koduna eklemeyin; ortam değişkenleri veya bir sır yöneticisi kullanın.