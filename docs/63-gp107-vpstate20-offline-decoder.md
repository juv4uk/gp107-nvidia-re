# 63 — GP107 VPState 2.0: офлайновий декодер і локатор BIT/PERF

## Мета

Інструмент scripts/decode_gp107_vpstate20.py має два режими:

- --offset — декодує VPState 2.0 за вже відомим byte offset;
- --locate — знаходить у вибраному option-ROM image один checksum-valid BIT directory, єдиний PERF token версії 2, а звідти резолвить P-state та VPState таблиці.

Обидва режими читають тільки звичайний файл, явно переданий користувачем. Це не інструмент отримання ROM із GPU і не повний VBIOS parser.

## Ланцюг BIT → PERF → VPState

Для одного вибраного image slice локатор перевіряє таку структуру:

1. BIT signature — байти ff b8 42 49 54 00 (FF B8 "BIT\\0").
2. Базовий BIT header має щонайменше 12 байтів. Поля byte 8/9/10 задають header size, token-entry size і кількість token entries. Сума всіх байтів header довжини header_size за модулем 256 повинна дорівнювати нулю.
3. Каталог починається після BIT header. Кожен token має ID, data version, data size та data pointer. Для entry довжиною менше 8 байтів pointer читається як 16-бітне little-endian поле; для entry від 8 байтів — як 32-бітне поле.
4. Для цього профілю потрібен рівно один token ID 0x50 (P) з data version 2 та щонайменше 0x3c байтів даних.
5. Перший dword PERF token — pointer P-state table. Dword за offset 0x38 — pointer VPState 2.0 table.
6. P-state header перевіряється за профілем GP107: 0x50, 10, 3, row_count, 6, 9, ...; повна таблиця повинна вкладатися в межі image.
7. VPState pointer передається до строгого decoder, який перевіряє 18-byte header і 10 clock dwords на рядок.

Усі pointers трактуються відносно вибраного image slice, а не відносно контейнера файлу. Це відповідає моделі ROM image, яку використовує upstream-парсер; коли файл містить кілька option-ROM images або нормалізований PROM bundle, треба передати правильні --image-offset та --image-length.

Локатор відхиляє нуль/кілька checksum-valid BIT directories, дублікати PERF tokens, невідомі версії токена, короткі token records, некоректні pointers, обрізані таблиці та неоднозначні межі. Він не обирає перший «схожий» каталог мовчки.

## VPState 2.0 profile

Для спостережуваного GP107 layout декодер вимагає:

| Поле | Значення | Значення для декодера |
|---|---:|---|
| byte 0 | 0x20 | VPState version 2.0 |
| byte 1 | 0x12 | header — 18 bytes |
| byte 2 | 0x01 | base entry — 1 byte |
| byte 3 | змінне | кількість рядків |
| byte 4 | 0x04 | clock entry — 4 bytes |
| byte 5 | 0x0a | 10 clock entries |
| byte 6 | індекс | boost row |
| byte 7 | збережений байт | семантика тут не виводиться |
| bytes 8–17 | непрозорі | зберігаються як hex |

Кожний рядок має 41 байт: один P-state level та десять 32-бітних little-endian clock words. Для slot k слово починається за адресою:

```text
row_start + 1 + 4*k,   k = 0..9
```

Частота і presence flag — word & 0x3fff. Нуль означає відсутній clock entry. Усі 32 біти зберігаються у raw_word, але семантика верхніх бітів не домислюється. Рівень 0xff позначає зарезервований рядок.

Byte 7 не називається turbo/factory index. Семантика GP102 16-byte header не переноситься на GP107 18-byte header.

## Запуск

Декодувати таблицю за відомим offset:

```sh
python3 scripts/decode_gp107_vpstate20.py /path/to/offline-image.bin --offset 0x1234
```

Знайти BIT → PERF v2 → VPState:

```sh
python3 scripts/decode_gp107_vpstate20.py /path/to/offline-image.bin --locate
python3 scripts/decode_gp107_vpstate20.py /path/to/multi-image.bin --locate \
  --image-offset 0x1000 --image-length 0x80000
```

Автоматичні fixtures:

```sh
python3 -m unittest tests.test_gp107_vpstate20
make test-gp107-vpstate20
```

## Відомі GP107 значення для регресій

В офлайновому звіті для GTX 1050 Ti 10de:1c82 наведені слова:

| Рядок | Slot | Raw little-endian word | Молодші 14 біт |
|---:|---:|---:|---:|
| 0 | 0 | 0x02854a15 | 2581 MHz |
| 0 | 2 | 0x036c0db0 | 3504 MHz |
| 3 | 0 | 0x02b80ae0 | 2784 MHz |

Вони використані лише як константи synthetic fixtures; ROM dump до репозиторію не додається. 3504 MHz збігається з NVIDIA stock Max Clocks Memory у наведеному звіті; це офлайнова звірка, не свідок запуску драйвера.

## Походження й межі доказів

- [nvdriver rom_bit.rs at 406242f](https://github.com/nvdriver/nvdriver/blob/406242ff4f6a9744cb92ca766d3ad7e5305c0f88/src/nvidia/src/gpu/rom_bit.rs) — BIT signature, header, checksum, directory entry widths і PERF token field map.
- [nvdriver gp107_clock_pstate.rs at 6810aed](https://github.com/nvdriver/nvdriver/blob/6810aed93155e9b28662bb386831d3588a6b9352/src/nvidia/src/gpu/gp107_clock_pstate.rs) — GP107 P-state table profile та VPState pointer offset 0x38.
- [nvdriver gp107_voltage.rs at 6810aed](https://github.com/nvdriver/nvdriver/blob/6810aed93155e9b28662bb386831d3588a6b9352/src/nvidia/src/gpu/gp107_voltage.rs) — BIT PERF v2 token resolution.
- [nvdriver PR #530 — commit efb50f37](https://github.com/nvdriver/nvdriver/commit/efb50f37dc3624474f741054cd7f1b8f0b7ded32) — clock decode uses bits 13:0 of each 32-bit word.
- [nvdriver PR #332 — offline GP107 ROM comparison](https://github.com/nvdriver/nvdriver/pull/332#issuecomment-7725386128) — values for GTX 1050 Ti 10de:1c82, independently checked by byte parser, no GPU run.

Код написаний незалежно як вузький parser документованих полів: vendor ROM, firmware, декомпільований код і Ghidra pseudocode не копіюються.

## Safety boundary

- Читається лише звичайний файл, явно переданий користувачем.
- Немає sysfs ROM node, PCI config, BAR/MMIO, GPU ioctl чи RM API.
- Немає kernel module, bind/unbind, firmware install/flash чи reboot.
- Немає висновків про clock programming, PMU, CUDA, first-open або runtime з офлайнового парсингу.
