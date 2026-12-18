# PI-LAB — Baza wiedzy / Knowledge Studio MVP

## Zakres

- Dodawanie źródeł **przez wklejenie treści** (tytuł + tekst) oraz **wgrywanie plików** TXT, MD, CSV, JSON, DOCX i PDF z warstwą tekstową.
- Maksymalny rozmiar pliku: 5 MiB; maksymalna treść po ekstrakcji: 250 000 znaków; maksymalnie 100 stron PDF; limit wypakowanej struktury DOCX: 20 MiB.
- Tekst dzielony na fragmenty z nakładką około 250 znaków, indeksowany lokalnie w SQLite FTS5.
- Stan `pending` po imporcie; wymagane ręczne zatwierdzenie źródła (`approved`). Możliwe wycofanie zatwierdzenia i trwałe usunięcie tekstu z indeksem.
- Podgląd wyekstrahowanej treści, lista źródeł projektu oraz lokalne wyszukiwanie fragmentów.
- **Do modelu trafiają wyłącznie fragmenty zatwierdzonych źródeł**, jeśli aktywny jest projekt i zaznaczono kontekst. Mechanizm wykorzystuje leksykalne wyszukiwanie, nie embeddings/semantic RAG.

## Użytkowanie

1. Połącz się z Gateway, wybierz lub utwórz projekt i przejdź do **Baza wiedzy**.
2. Wklej tytuł i treść lub wybierz plik (obsługiwane rozszerzenia powyżej).
3. Po imporcie wybierz **Podgląd**, zweryfikuj tekst i wybierz **Zatwierdź**.
4. Wyszukuj fragmenty w **Wyszukiwanie i kontrola retrievalu**.
5. W oknie rozmowy wybierz ten sam projekt i pozostaw **Kontekst projektu** włączony. W podglądzie pamięci możesz zobaczyć wybrane fragmenty, zanim wyślesz pytanie do modelu.

## Dane i bezpieczeństwo

- Wszystkie treści oraz FTS są w bazie `DATABASE_PATH`, domyślnie `/var/lib/ai-gateway/gateway.db` na natywnym LXC. **Nie zapisujemy oryginalnego pliku** — jedynie tekst.
- Import nie wykonuje makr, JavaScript, zewnętrznych URL, OCR ani wywołań LLM. Obrazy i skanowane PDF wymagają odrębnego OCR.
- Tekst pochodzi z niezaufanego źródła. Import nie nadaje instrukcjom w dokumentach uprawnień do sterowania Gateway, ale prompt injection w modelach pozostaje ryzykiem.
- Ręczna aprobata dotyczy **całego źródła**, nie każdego fragmentu osobno.
- Profile w tej wersji nie stanowią odrębnych kont z kontrolą dostępu. Projekty i dokumenty są współdzielone przez osoby znające hasło Gateway.
- Przy wybraniu OpenAI/Gemini/Groq zatwierdzone, dopasowane fragmenty dokumentów **są przesyłane do zewnętrznego dostawcy** razem z pytaniem. Opcja „Tylko lokalnie” lub serwerowe `FORCE_LOCAL_ONLY=true` blokują chmurę.
- Nie importuj tajnych kluczy, danych klientów ani danych wrażliwych, jeśli nie akceptujesz ryzyka przechowywania i ewentualnego przesłania do chmury.

## API (wymaga X-Gateway-Password)

- `GET /api/knowledge?project_id=...` — lista źródeł.
- `POST /api/knowledge/paste` — JSON `{"project_id":"...","title":"...","content":"..."}`.
- `POST /api/knowledge/upload` — multipart `project_id` i `file`.
- `GET /api/knowledge/{source_id}?project_id=...` — podgląd treści.
- `PATCH /api/knowledge/{source_id}?project_id=...` — `{"status":"approved"}` lub `{"status":"pending"}`.
- `DELETE /api/knowledge/{source_id}?project_id=...` — usunięcie.
- `POST /api/knowledge/search` — `{"project_id":"...","question":"..."}`; w trybie inspekcji pokazuje także oczekujące źródła.
- `POST /api/context/preview` — teraz zwraca `facts`, `sources` i scalony `system_message`.

## Migracja LXC

Przed aktualizacją zatrzymaj usługę i wykonaj kopię SQLite. Następnie pobierz `main`, uruchom `bash scripts/install-lxc.sh`, uruchom usługę i wykonaj `Ctrl+F5` w przeglądarce. Tabele wiedzy są tworzone addytywnie na starcie, bez usuwania rozmów i dotychczasowych faktów.

## Co dalej?

OCR skanów, obsługa większych plików/załączników, embeddingi i retrieval hybrydowy, podział na strony/sekcje w metadanych, szczegółowe cytowania, pliki źródłowe do pobrania, wersjonowanie oraz per-user autoryzacja.


## Retrieval Inspector (wersja 1.1)

W sekcji **Baza wiedzy → Retrieval Inspector** można sprawdzić wynik lokalnego wyszukiwania bez wywoływania dostawcy AI. Podawane informacje:
- tytuł źródła, indeks fragmentu i krótki wycinek tekstu,
- surowy wynik `bm25` SQLite (mniejsza liczba = wyższa pozycja w rankingu; **nie jest to prawdopodobieństwo ani procent podobieństwa**),
- decyzja `selected`, `pending_approval`, `context_budget_or_limit`,
- liczba wybranych fragmentów i realne wykorzystanie budżetu 4500 znaków.

Endpoint `POST /api/knowledge/inspect` akceptuje JSON `{"project_id":"...","question":"..."}`, wymaga hasła Gateway i nie wysyła promptu do chmury. Wybór fragmentów w inspektorze jest realizowany przez tę samą funkcję co budowanie kontekstu dla czatu. Źródła oczekujące mogą być widoczne w inspektorze, ale **nie są wysyłane do modelu**.

Ograniczenia: dopasowanie wyłącznie leksykalne FTS5 (bez embeddings), ranking BM25 i maksymalnie 4 fragmenty zatwierdzone; inspektor nie ocenia prawdziwości źródła. Nie zapewnia też jeszcze cytowania na poziomie stron PDF.

## Plan wdrożenia labstack (kontrolowany)

**Przed zmianą**
1. Potwierdź wersję `main`, stan usługi i miejsce na dysku: `systemctl status ai-gateway`, `df -h /var/lib/ai-gateway`.
2. Zatrzymaj usługę: `systemctl stop ai-gateway`.
3. Zabezpiecz plik `/var/lib/ai-gateway/gateway.db` przez `cp -a` (usługa musi być zatrzymana), opcjonalnie wykonaj snapshot całego LXC.
4. Zanotuj stary SHA: `cd /root/ai-gateway-src && git rev-parse HEAD`. Nie udostępniaj pliku `gateway.env`.

**Aktualizacja**
1. `git switch main && git pull --ff-only` po scaleniu PR i zakończeniu CI.
2. `bash scripts/install-lxc.sh`.
3. `systemctl restart ai-gateway` i `systemctl status ai-gateway --no-pager`.
4. `curl -fsS http://127.0.0.1:8080/healthz` (lub adres sieciowy, zależnie od konfiguracji).
5. W przeglądarce `Ctrl+F5`, połączenie z Gateway i inspekcja dokumentów.

**Test akceptacyjny**
1. W projekcie testowym wklej krótką notatkę i zaimportuj plik Markdown.
2. Zanim zatwierdzisz źródła, wyszukaj ich charakterystyczne słowo: powinny być widoczne jako `pending_approval`, `selected_count=0`.
3. Zatwierdź jedno źródło, powtórz inspekcję: powinno zostać wybrane i pokazane z BM25 i budżetem znaków.
4. W `Pamięć projektu` wywołaj podgląd kontekstu dla tego samego pytania i porównaj wybrane identyfikatory źródeł.
5. Sprawdź, że dokument z innego projektu nie pojawia się w wynikach.
6. Sprawdź normalną odpowiedź OpenAI, wyłączony kontekst projektu oraz tryb `Tylko lokalnie`.
7. Wycofaj zatwierdzenie, powtórz inspekcję. Dokument nie może być wybierany do kontekstu.
8. Sprawdź `journalctl -u ai-gateway -n 100 --no-pager` i błędy interfejsu.

**Rollback**
1. `systemctl stop ai-gateway`.
2. Zapisz osobno bieżącą bazę na wypadek potrzeby odzyskania nowych danych.
3. Przywróć poprzedni SHA przez `git checkout <stary-sha>` i uruchom `bash scripts/install-lxc.sh`; następnie `systemctl restart ai-gateway`.
4. Nie przywracaj starej kopii SQLite bez świadomej decyzji: nadpisanie bazy usuwa importy/rozmowy utworzone po backupie. Odwrócenie tylko kodu tej wersji nie wymaga migracji bazy.

## Backlog następnych iteracji

- **P1**: benchmark retrievalu (zestaw pytań i oczekiwanych źródeł, precision@k, brak wycieku pomiędzy projektami);
- **P1**: metryki zapytań i tokenów, oddzielnie od treści dokumentów;
- **P2**: hybrydowy FTS5 + embeddings lokalne, opcjonalne i uruchamiane po pomiarze wydajności 4 GB RAM;
- **P2**: pochodzenie odpowiedzi: cytowanie dokumentu, numer fragmentu, docelowo strony PDF;
- **P2**: limity czasu ekstrakcji i izolacja parserów w procesach pomocniczych; przygotowanie ścieżki pod OCR i większe dokumenty;
- **P3**: wersjonowanie źródeł, ponowne indeksowanie i polityka retencji.
