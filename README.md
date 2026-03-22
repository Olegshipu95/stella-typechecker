# Проект ЯПССТ 2026. Этап 1

## Описание

Реализовал Олег Шипулин

Реализация тайпчекера для языка Stella в рамках первого этапа проекта по курсу
«Языки программирования. Семантика и системы типов».

## Использованный стек

- **Язык реализации:** Python 3
- **Парсинг:** ANTLR4 (готовые грамматики `stellaLexer.g4` и `stellaParser.g4`)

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

---

## Процесс сборки

### 1) Установка зависимостей

```powershell
python -m pip install -r requirements.txt
```

### 3) Сборка/генерация через Makefile

В проекте есть `Makefile` с целями:

- `make install` — установить зависимости
- `make generate` — пересобрать ANTLR-парсер
- `make test` — запустить все тесты
- `make test-core` — сравнение с эталоном в Docker
- `make test-optional` — тесты необязательных расширений
- `make compare` — алиас для сравнения с эталоном

---

## Запуск


```powershell
python .\typechecker.py < .\program.stella
```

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

### Набор тестов (29 штук)

Покрытие тестов:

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

Скрипт печатает подробный отчет по каждому тесту и сводку в конце.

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

---