# Zasady pisania kodu Python w tym projekcie

Reguły pochodzą z książki B. Slatkina „Efektywny Python”, wyd. III (125 sposobów). Numer w nawiasie (§N) to numer sposobu. Stosuj je do każdego kodu, który piszesz lub zmieniasz. Czego nie zmieniasz, tego nie przepisuj „przy okazji” – zgłoś, jeśli zauważysz naruszenie.

W tym repozytorium dwie reguły stąd mają pierwszeństwo przed globalnymi zasadami użytkownika: docstringi w publicznym API (§118) i nowy test dla nowej logiki lub poprawionego błędu. Pozostałe globalne zasady obowiązują bez zmian.

Część reguł sprawdza automat: ruff i mypy (konfiguracja w `pyproject.toml`) oraz hook w `.claude/hooks/lint_python.py`, który po każdej edycji pliku `.py` formatuje go i zwraca Ci listę błędów. Większości reguł poniżej (dobór struktur danych, zakres `try`, użycie mocków, projekt klas) nie sprawdzi żadne narzędzie – tych pilnujesz sam.

## Zanim powiesz „gotowe”

1. `uv run ruff check . && uv run ruff format --check .` – zero błędów.
2. `uv run mypy` – zero błędów (tryb strict).
3. Testy przechodzą. Nowa logika lub poprawiony błąd = nowy test.
4. Nie wyciszaj reguł, żeby przeszło. `# noqa` i `# type: ignore` tylko z kodem reguły i jednozdaniowym uzasadnieniem w tej samej linii. Nie zmieniaj konfiguracji ruff/mypy bez zgody użytkownika.

## Środowisko (§1, §116–117)

- Pakiety tylko przez `uv` (`uv add`, `uv add --dev`, `uv run ...`), nigdy `pip`.
- Nowa zależność: najpierw sprawdź, czy wystarczy biblioteka standardowa; potem `uv add` i podaj użytkownikowi licencję.
- Wersję Pythona sprawdzaj przez `sys.version_info >= (3, X)`, nigdy `sys.version`.

## Czytelność (§2–9)

- Nazwy: `snake_case` funkcje i zmienne, `CamelCase` klasy, `WIELKIE_LITERY` stałe, `_nazwa` elementy wewnętrzne.
- Pusty kontener: `if not items:`, nigdy `len(items) == 0` ani `if len(items):`.
- Wyrażenie, które czyta się jak zagadkę, albo ta sama logika w 2+ miejscach → funkcja pomocnicza lub zmienne pośrednie z dobrymi nazwami (§4).
- `x or default` tylko wtedy, gdy `0`, `""` i `[]` naprawdę znaczą „brak”. W przeciwnym razie `if x is None:` (§4).
- Rozpakowuj zamiast indeksować: `host, port = addr`, `first, *rest = seq`, `for k, (a, b) in ...` (§5, §16).
- Krotka jednoelementowa zawsze `(x,)`. Pilnuj przecinka na końcu linii (§6).
- `a if cond else b` tylko w jednej linii i z prostymi gałęziami; inaczej zwykły `if`. Nigdy `cond and x or y` (§7).
- Walrus `:=`, gdy wartość jest potrzebna w warunku i w bloku. W większym wyrażeniu zawsze w nawiasie: `if (n := len(s)) > 3:` (§8, §42).
- `match` tylko do destrukturyzacji (dict z JSON-a, krotki, obiekty). Stała w `case` zawsze z kropką (`Status.DONE`), nigdy goła nazwa. Ostatni jest `case _:` z obsługą lub `raise`. Proste porównania → `if` (§9).

## Napisy i bajty (§10–16)

- Bajty dekoduj na wejściu, koduj na wyjściu; w środku tylko `str` (§10).
- `open()` w trybie tekstowym zawsze z `encoding="utf-8"`; dane binarne `"rb"`/`"wb"` (§10).
- Formatowanie tylko f-stringami, nie `%` ani `.format()` (§11).
- W logach, komunikatach błędów i `__repr__` wstawiaj wartości przez `!r` (§12).
- Każda klasa domenowa ma czytelny `__repr__` (dataclass daje go sama) (§12).
- W listach, krotkach i argumentach sklejaj napisy jawnie przez `+`, nigdy przez sąsiednie literały (§13).
- Wycinki bez zbędnych `0` i `len()`: `a[:3]`, `a[-3:]`. Uwaga: `a[-n:]` przy `n == 0` zwraca całość (§14).
- Nie łącz kroku ze startem i końcem w jednym wycinku – rozbij na dwa albo użyj `itertools.islice` (§15).

## Pętle i iteratory (§17–24)

- `enumerate(x, 1)` zamiast `range(len(x))`; `d.items()` zamiast `d[k]` w pętli.
- `zip(a, b, strict=True)`, gdy wejścia mają mieć równą długość (§18).
- Bez `else` po `for`/`while` – użyj funkcji z wczesnym `return` (§19).
- Nie używaj zmiennej pętli za pętlą; wynik przypisz jawnie przed pętlą (§20).
- Funkcja, która przechodzi dane więcej niż raz, przyjmuje kontener, nie iterator: typ `Collection[T]`/`Sequence[T]`, a gdy przyjdzie iterator (`iter(x) is x`) – `TypeError` (§21).
- Nie zmieniaj kolekcji, po której iterujesz. Iteruj po kopii albo zbierz zmiany i scal je po pętli (§22).
- `any()`/`all()` z wyrażeniem generatorowym, nie listą. `all([])` to `True` – puste wejście sprawdź osobno, jeśli to błąd (§23).
- Zanim napiszesz pętlę, sprawdź `itertools`: `batched`, `pairwise`, `chain`, `islice`, `product`, `accumulate` (§24).

## Słowniki (§25–29)

- Brak klucza i prosta wartość: `d.get(k, domyślna)`. Liczniki: `Counter`. Grupowanie we własnym stanie: `defaultdict` (§26–27).
- `setdefault` tylko dla tanich wartości (§27). Wartość zależna od klucza: podklasa `dict` z `__missing__` (§28).
- Nie zakładaj kolejności kluczy w obiekcie „jak słownik”, który nie jest `dict` (§25).
- `dict` w `dict`, `dict` jako rekord albo krotka z 3+ polami → `@dataclass` (§29).

## Funkcje (§30–39)

- Nie zmieniaj argumentów (list, dict, obiektów), chyba że nazwa i docstring mówią to wprost. W przeciwnym razie pracuj na kopii (§30).
- Więcej niż 3 zwracane wartości → dataclass, nie krotka (§31).
- Błąd sygnalizuj wyjątkiem, nie `None` ani krotką `(ok, wynik)`. `None` tylko wtedy, gdy „brak” to normalny wynik – wtedy typ `-> X | None` (§32).
- Domyślne `[]`, `{}`, `datetime.now()` itp.: `=None`, `if x is None:` w ciele i opis prawdziwej wartości w docstringu (§36).
- Flagi `bool` i opcje tylko jako keyword-only (po `*`). Parametry, których nazwy są szczegółem implementacji – positional-only (przed `/`) (§35, §37).
- Nowy parametr istniejącej funkcji: keyword-only z wartością domyślną (§34–35).
- Każdy własny dekorator używa `@functools.wraps(func)` (§38).
- Stan większy niż jedna flaga → klasa z `__call__`, nie `nonlocal` (§33, §48).
- Przypinanie argumentów: `functools.partial`, nie lambda (§39).

## Konstrukcje składane i generatory (§40–47, §89)

- Lista składana zamiast `map`/`filter` z lambdą (§40).
- Najwyżej dwa wyrażenia sterujące (`for`/`if`) w jednej konstrukcji składanej; więcej → zwykłe pętle (§41).
- Funkcja zbierająca wyniki przez `append`, a wołający tylko iteruje → generator z `yield` (§43).
- Duże dane i strumienie: wyrażenia generatorowe `(...)` łączone w łańcuch (§44).
- `yield from g` zamiast `for x in g: yield x` (§45).
- Nie używaj `generator.send()` ani `throw()` – przekaż iterator jako argument albo użyj klasy ze stanem (§46–47).
- Generator nie otwiera plików ani połączeń: wołający otwiera je w `with` i przekazuje uchwyt (§89).

## Klasy i atrybuty (§48–66)

- Klasa na dane: `@dataclass`. Wartości niezmienne i klucze słowników: `frozen=True`, zmiany przez `dataclasses.replace()` (§51, §56).
- Domyślny kontener w dataclass: `field(default_factory=list)` (§51).
- Konstruktor rodzica: `super().__init__()` bez argumentów (§53).
- Pola wewnętrzne `_pole`; `__pole` tylko przeciw kolizji nazw z podklasami spoza projektu (§55).
- Rosnący łańcuch `isinstance`/`elif` po typach → metoda w podklasach albo `functools.singledispatch` (§49–50).
- Alternatywne konstruktory przez `@classmethod`, w środku `cls(...)` (§52).
- Domieszki (mix-in) bez atrybutów i bez `__init__` (§54).
- Własny kontener dziedziczy z `collections.abc` (`Sequence`, `Mapping`...) (§57).
- Publiczne atrybuty zamiast `get_x()`/`set_x()`; walidacja przez `@property`. Getter jest szybki i bez efektów ubocznych – I/O i ciężkie liczenie to zwykła metoda (§58).
- Zmiana modelu danych: `@property` ze starą nazwą i setterem, żeby nie łamać wywołań (§59).
- Ta sama walidacja w wielu polach → deskryptor z `__set_name__`; stan trzymaj w obiekcie właściciela (§60, §64).
- Walidacja i rejestr podklas: `__init_subclass__` (z `super().__init_subclass__()`), nie metaklasa. Zmiana wszystkich metod klasy: dekorator klasy (§62–63, §66).
- W `__getattr__` brak atrybutu to `AttributeError`; w `__getattribute__` / `__setattr__` sięgaj do pól przez `super()` (§61).

## Współbieżność (§67–79)

- `subprocess.run(..., check=True, timeout=...)` (§67).
- Wątki tylko do czekania na I/O. Obliczenia równolegle: `ProcessPoolExecutor` (§68, §79).
- Wspólny stan wątków zmieniaj tylko w `with lock:`; wolne I/O przed blokadą (§69).
- Nie twórz wątku na zadanie: `ThreadPoolExecutor(max_workers=...)`, wyniki i wyjątki przez `future.result()` (§72, §74).
- `queue.Queue` między etapami potoku zawsze z `maxsize` (§70).
- Tysiące operacji I/O: `async def`, `await`, `asyncio.gather` (§75).
- W coroutine nic blokującego (`time.sleep`, `open`, klient HTTP bez async): `asyncio.to_thread` (§78).

## Wyjątki (§80–91, §121)

- W `try` tylko wywołanie, którego błąd obsługujesz; dalszy ciąg w `else`, sprzątanie w `finally` albo `with` (§80, §83).
- `raise` – błąd, który obsłuży wołający (wpisz go do sekcji `Raises:` docstringu). `assert` – tylko Twoje wewnętrzne założenie, nigdy walidacja wejścia (§81).
- Powtarzane `try/finally` → `@contextmanager` z `try/finally` wokół `yield` (§82).
- Nigdy gołe `except:` ani `except ...: pass`. `except Exception` tylko na granicy (pętla serwera, worker) i zawsze z `logger.exception(...)` albo ponownym `raise` (§85).
- Tłumaczenie wyjątku: `raise NowyBlad(...) from e` (§88).
- Pakiet z publicznym API ma własny wyjątek bazowy (`class Error(Exception)`), po którym dziedziczą pozostałe. `except` od najbardziej szczegółowych (§121).
- Własne wyjątki dziedziczą po `Exception`, nigdy po `BaseException` (§86).
- Zmienna z `except ... as e` znika po bloku – potrzebna dalej? Przypisz ją do innej nazwy (§84).
- Nigdy `eval`/`exec` na danych z zewnątrz: `int()`, `json`, `ast.literal_eval` (§91). `pickle` tylko z zaufanego źródła (§107).

## Wydajność i struktury danych (§92–106)

- Nie optymalizuj bez pomiaru: najpierw `cProfile`, warianty porównuj w `timeit` (§92–93).
- Ciężki, rzadko używany moduł możesz importować w funkcji (CLI, zimny start) – z komentarzem, dlaczego (§98).
- Duże bufory bajtów tnij przez `memoryview` (§99).
- Sortowanie przez `key=`, kilka kryteriów jako krotka. `lista.sort()` zwraca `None`; nową listę daje `sorted()` (§100–101).
- Szukanie w posortowanej liście: `bisect`. Kolejka FIFO: `collections.deque`, nigdy `list.pop(0)`. Priorytety: `heapq` (§102–104).
- Czas: `datetime` zawsze ze strefą, obliczenia i zapis w UTC, `zoneinfo.ZoneInfo` przy wyświetlaniu, przeliczanie przez `astimezone()`, nie `replace(tzinfo=...)` (§105).
- Pieniądze: `Decimal("4.35")` z napisu, zaokrąglanie `quantize(Decimal("0.01"), rounding=...)`. Nigdy `float` (§106).

## Testy (§108–114)

- Używaj frameworka, który projekt już ma:
  - unittest: `TestCase`, `assertEqual`/`assertRaises` (nie goły `assert`), tabela przypadków przez `subTest`, stan przez `setUp`/`tearDown` (§108, §110);
  - pytest: goły `assert` jest OK (pytest pokazuje wartości), tabela przez `@pytest.mark.parametrize`, stan przez fixtures.
- Najpierw test integracyjny na prawdziwych obiektach. Mocki tylko dla trudnych zależności: sieć, czas, zewnętrzne API (§109, §111).
- Mock zawsze ze `spec` (`Mock(spec=Klasa)`, `create_autospec`); wywołania sprawdzaj przez `assert_called_once_with` (§111–112).
- Czas i zależności wstrzykuj argumentem keyword-only zamiast patchować `datetime` (§111).
- Floaty porównuj z tolerancją: `assertAlmostEqual`, `pytest.approx`, `math.isclose` (§113).
- Nie zostawiaj `breakpoint()` ani `print` do debugowania (§114).

## Moduły, API i dokumentacja (§118–124)

- Docstring w każdym publicznym module, klasie i funkcji: pierwsza linia to cel, potem argumenty, wynik i wyjątki. Nie powtarzaj typów z adnotacji (§118).
- Adnotacje typów w całym nowym kodzie, obowiązkowo na granicach API (§124).
- Nigdy `from x import *`. Publiczne API przez `__all__` i re-eksport w `__init__.py` (§119).
- Cykl importów → wspólny kod do osobnego modułu niżej w drzewie zależności (§122).
- Zmiana publicznego API: najpierw `warnings.warn(..., DeprecationWarning, stacklevel=2)`, dopiero potem usunięcie (§123).
