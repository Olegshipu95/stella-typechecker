# Проект ЯПССТ: тайпчекер Stella (этапы 1–3)

## Описание

Реализовал Олег Шипулин

Реализация тайпчекера для языка Stella по курсу
«Языки программирования. Семантика и системы типов» (этапы 1–3 по заданию).

---


## Что реализовано

Поддержаны конструкции, требуемые в условии этапа 1:

1. Ядро языка:
   - `Bool`, `Nat`
   - `true`, `false`, `0`, `if`, `succ`, `Nat::iszero`, `Nat::rec`
   - функции одного аргумента, анонимные функции, применение
   - переменные
2. `#unit-type`:
   - `Unit`, `unit`
3. `#pairs`, `#tuples`:
   - кортежи и доступ по индексу `e.i`
4. `#records`:
   - записи и доступ к полям `e.label`
5. `#let-bindings`:
   - `let <var> = ... in ...` (через `PatternVar`)
6. `#type-ascriptions`:
   - `<expr> as <type>`
7. `#sum-types`:
   - `inl`, `inr`, `match`
8. `#lists`:
   - `[]`, `cons`, `List::head`, `List::tail`, `List::isempty`
9. `#variants`:
   - `<| label = expr |>` и `match` по вариантам
10. `#fixpoint-combinator`:
    - `fix(expr)`

Также реализована проверка отсутствия `main`, дубликатов объявлений функций и вывод первой
обнаруженной ошибки.

### Дополнительно реализованные расширения

Поверх обязательного этапа 1 добавлены необязательные расширения:

- `#natural-literals` — поддержка натуральных литералов
- `#nested-function-declarations` — вложенные объявления функций внутри `fn`
- `#nullary-functions` и `#multiparameter-functions`:
  - функции с 0 и несколькими параметрами
  - вызовы с 0 и несколькими аргументами
  - проверка арности для `main`, лямбд и вызовов

Добавлены коды ошибок из раздела необязательных расширений:

- `ERROR_INCORRECT_ARITY_OF_MAIN`
- `ERROR_INCORRECT_NUMBER_OF_ARGUMENTS`
- `ERROR_UNEXPECTED_NUMBER_OF_PARAMETERS_IN_LAMBDA`

### Этап 2 (ветка `stage-2`)

Реализовано по [ЯПССТ 2025. Проект. Этап 2.pdf](ЯПССТ%202025.%20Проект.%20Этап%202.pdf):

- все обязательные конструкции этапа 1;
- `#sequencing` (`e1 ; e2`);
- `#references` (`&T`, `new`, `*`, `:=`, адреса памяти);
- `#panic` (`panic!`);
- `#exceptions` и `#exception-type-declaration` (`throw`, `try`/`with`, `try`/`catch`);
- `#structural-subtyping` (подтипизация только если расширение объявлено в программе);
- `#type-cast` (`cast as`);
- `#top-type`, `#bottom-type`;
- `#ambiguous-type-as-bottom` (неоднозначности через `Bot` вместо части ошибок).

Коды ошибок этапа 2: `ERROR_EXCEPTION_TYPE_NOT_DECLARED`, `ERROR_AMBIGUOUS_THROW_TYPE`,
`ERROR_AMBIGUOUS_REFERENCE_TYPE`, `ERROR_AMBIGUOUS_PANIC_TYPE`, `ERROR_NOT_A_REFERENCE`,
`ERROR_UNEXPECTED_MEMORY_ADDRESS`, `ERROR_UNEXPECTED_REFERENCE`, `ERROR_UNEXPECTED_SUBTYPE`,
а также при дубликате `exception type`: `ERROR_DUPLICATE_EXCEPTION_TYPE`.

Дополнительно (баллы в ТЗ): `#try-cast-as` и образец `#type-cast-patterns` (`PatternCastAs`) —
базовая проверка типов в тайпчекере; `#open-variant-exceptions` не реализованы.

### Этап 3 ([ЯПССТ 2026. Проект. Этап 3.pdf](ЯПССТ%202026.%20Проект.%20Этап%203.pdf))

Реализовано поверх этапов 1–2:

- `#type-reconstruction` — тип `auto`, свежие метапеременные `?Tn`, генерация ограничений и унификация (Pierce §22.3);
- `#universal-types` — `generic fn`, `forall`, `generic [T] ...`, применение типов `e[T]`, System F (импредикативно).

Коды ошибок этапа 3:

- `ERROR_OCCURS_CHECK_INFINITE_TYPE`
- `ERROR_NOT_A_GENERIC_FUNCTION`
- `ERROR_INCORRECT_NUMBER_OF_TYPE_ARGUMENTS`
- `ERROR_UNDEFINED_TYPE_VARIABLE`

Дополнительно: `ERROR_DUPLICATE_TYPE_PARAMETER` (повторяющиеся типовые параметры).

Расширения `#type-reconstruction` и `#universal-types` независимы: без объявления в `extend with` соответствующий синтаксис отклоняется.

---

## Процесс сборки

### 1) Установка зависимостей

```powershell
python -m pip install -r requirements.txt
```

Эквивалент через Makefile:

```powershell
make install
```

### 2) Генерация парсера ANTLR

Если в репозитории нет сгенерированных `stellaLexer.py`, `stellaParser.py` и связанных файлов, их нужно получить из грамматик `stellaLexer.g4` и `stellaParser.g4`.

Требования: **Java** и JAR **ANTLR 4** в корне проекта — по умолчанию ожидается файл `antlr-4.13.2-complete.jar`.

```powershell
make generate
```

Другая версия Python или другое имя JAR:

```powershell
make PYTHON=python3 generate
make generate ANTLR_JAR=antlr-4.13.2-complete.jar
```

Удалить сгенерированные артефакты ANTLR (перед чистой перегенерацией):

```powershell
make clean
```

### 3) Makefile: список целей

В корне проекта лежит `Makefile`. Краткая справка по целям:

```powershell
make help
```

| Цель | Действие |
|------|----------|
| `make install` | `pip install -r requirements.txt` |
| `make generate` | Пересборка парсера из `.g4` (нужны Java и `$(ANTLR_JAR)`) |
| `make clean` | Удаление сгенерированных `stellaLexer.py`, `stellaParser.py` и т.п. |
| `make test` | Полный прогон: `test-core`, `test-optional`, `test-stage2`, `test-stage3` |
| `make test-core` | `compare_with_reference.py`: локальный тайпчекер и эталон в Docker (`fizruk/stella`), программы этапа 1 и этапа 2 |
| `make test-optional` | `test_optional_extensions.py` (необязательные расширения этапа 1) |
| `make test-stage2` | `test_stage2.py` (обязательные сценарии этапа 2) |
| `make test-stage3` | `test_stage3.py` (реконструкция типов и универсальные типы) |
| `make compare` | То же, что `make test-core` |

Для `make test-core` и `make compare` нужен установленный **Docker** и доступ к образу `fizruk/stella` (первый запуск может занять время из‑за загрузки образа).



---

## Запуск


```powershell
Get-Content .\program.stella | python .\typechecker.py
```

В классической `cmd.exe` можно передать файл как stdin так: `python typechecker.py < program.stella`.

Коды выхода:

- `0` — типизация успешна
- `!= 0` — обнаружена ошибка

---

## Формат вывода ошибок

При ошибке в `stderr` выводится:

1. код ошибки
2. текстовое описание с контекстом (ожидаемый/фактический тип, выражение и т.д.)

Тайпчекер останавливается на **первой** найденной ошибке.

---

## Минимальные примеры

### Корректная программа

```stella
language core;

fn main(n : Nat) -> Nat {
  return succ(n)
}
```

Ожидаемый результат:

```text
OK
```

### Программа с ошибкой типов

```stella
language core;

fn main(n : Nat) -> Nat {
  return if Nat::iszero(n) then false else true
}
```

Ожидается ошибка вида `ERROR_UNEXPECTED_TYPE_FOR_EXPRESSION`.

---

## Какие тесты написаны

Для проверки написан отдельный скрипт `compare_with_reference.py`, который:

- запускает тесты по одному;
- для каждого теста запускает:
  - тайпчекер;
  - эталон (`docker run -i --rm fizruk/stella typecheck`);
- запускает каждый тест до естественного завершения процесса;
- сравнивает коды завершения и первый найденный `ERROR_*` тег.

### Набор тестов (`compare_with_reference.py`)

В скрипте два блока: программы **этапа 1** (ядро и расширения из первого набора) и программы **этапа 2**. Итоговая сводка в конце вывода показывает совпадение кодов выхода и первого тега `ERROR_*` с образом Docker `fizruk/stella`.

Покрытие тестов этапа 1:

- успешные кейсы ядра: `succ`, `if`, `Nat::rec`, лямбда/применение;
- ошибки ядра: `ERROR_MISSING_MAIN`, `ERROR_UNDEFINED_VARIABLE`, `ERROR_NOT_A_FUNCTION`;
- кортежи: корректный доступ, `ERROR_NOT_A_TUPLE`, `ERROR_TUPLE_INDEX_OUT_OF_BOUNDS`;
- записи: корректный доступ, `ERROR_UNEXPECTED_FIELD_ACCESS`, `ERROR_DUPLICATE_RECORD_FIELDS`;
- суммы и `match`: успешный кейс, неоднозначность типа, пустой `match`, неполный `match`;
- варианты: успешный `match`, неоднозначность типа варианта;
- списки: успешные и ошибочные кейсы для `head`/пустого списка;
- `fix`: корректный и некорректный (`ERROR_NOT_A_FUNCTION`);
- дубликаты функций: `ERROR_DUPLICATE_FUNCTION_DECLARATION`.

### Как запустить тесты

```powershell
python .\compare_with_reference.py
```

или:

```powershell
make test-core
```

Скрипт печатает подробный отчёт по каждому тесту и сводку в конце (отдельно для этапа 1 и этапа 2).

Полный набор всех автоматических тестов проекта:

```powershell
make test
```

(последовательно: сравнение с Docker, необязательные расширения этапа 1, сценарии этапов 2 и 3.)

### Тесты для необязательных расширений

Отдельный скрипт: `test_optional_extensions.py`.

Покрытые кейсы:

- корректные: натуральные литералы, nullary/multiparameter функции, вложенные функции;
- ошибочные:
  - `ERROR_INCORRECT_ARITY_OF_MAIN`
  - `ERROR_INCORRECT_NUMBER_OF_ARGUMENTS`
  - `ERROR_UNEXPECTED_NUMBER_OF_PARAMETERS_IN_LAMBDA`

Запуск:

```powershell
python .\test_optional_extensions.py
```

или через Makefile:

```powershell
make test-optional
```

### Тесты этапа 2 (`test_stage2.py`)

Сценарии из задания этапа 2 (ссылки, исключения, приведения типов, `#ambiguous-type-as-bottom` и т.д.) без Docker.

Запуск:

```powershell
python .\test_stage2.py
```

или:

```powershell
make test-stage2
```

### Тесты этапа 3 (`test_stage3.py`)

Сценарии реконструкции типов и универсальных типов (без Docker).

Запуск:

```powershell
python .\test_stage3.py
```

или:

```powershell
make test-stage3
```

Сравнение с эталоном Docker для этапа 3 включено в `compare_with_reference.py` (блок `Stage 3`).

---