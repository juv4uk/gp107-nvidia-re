<!-- vyshnia-logo -->
<h5 align="center"><samp>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;,-.&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/&nbsp;&nbsp;,'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/&nbsp;&nbsp;/&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;.--'.-'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/&nbsp;&nbsp;.&nbsp;&nbsp;\&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;'&nbsp;.&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;\&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;/&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;`---'&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;<br>
&nbsp;.-~~~~~~~~~~~~~~~~~~~~~-.<br>
&nbsp;(&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;~&nbsp;&nbsp;)<br>
&nbsp;`-.__.-~~-.__.-~~-.__.--'<br>
&nbsp;|&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;|<br>
&nbsp;|=======================|<br>
&nbsp;|&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;*&nbsp;&nbsp;.&nbsp;&nbsp;|<br>
&nbsp;|_______________________|
</samp></h5>

# gp107-nvidia-re

**Автор · Author:** [AHAPXICT](https://github.com/juv4uk)

**Виправлення історичної атрибуції інструментів:** [заява власника](docs/AUTHORSHIP-ATTRIBUTION-CORRECTION-2026-12-23.md).

Дослідницькі матеріали про протокол взаємодії з драйвером NVIDIA Pascal **GP107** (GeForce GTX 1050 Ti) у Linux: вузли пристроїв, номери `ioctl`, класи команд Resource Manager (RM) і шлях від публічних точок входу CUDA до `/dev/nvidia*`. Репозиторій — дослідницька база знань із невеликими незалежно написаними пробниками мовами C і Free Pascal. Це **не** заміна CUDA Runtime і **не** сховище вихідного коду, декомпіляторного псевдокоду чи двійкових файлів NVIDIA. Два раніше наявні фрагменти Ghidra-псевдокоду вилучено з публічних JSON-доказів; решту записів збережено.

**Усі ці досліди AHAPXICT проводить виключно на своєму залізі.**

## Що доведено

- **Обчислення на відкритому драйвері:** додавання векторів пройшло на справжній GTX 1050 Ti через Nouveau/NVK, з власним кодом і власним генератором SPIR-V, без коду NVIDIA. [Доказ](docs/14-nvk-vector-add-compute-result.md).
- **Плату під відкритим драйвером упізнано**, Vulkan її бачить. [Доказ](docs/13-nouveau-nvk-boot-witness-result.md).
- **108 точок заміру** швидкодії закритого драйвера, разом із методом і межами. [Матриця](docs/21-proprietary-performance-matrix.md).
- **Шлях від `cuInit` до запуску ядра на GPU** простежено й описано: [вхід](docs/01-cuInit-flow.md), [пам'ять і запуск](docs/02-cuMemAlloc-and-launch.md).

## Середовище, на якому перевірено результати

| Параметр | Значення |
|---|---|
| GPU | `01:00.0 NVIDIA Corporation GP107 [GeForce GTX 1050 Ti] [10de:1c82]` |
| Архітектура | Pascal, SM 6.1 (`sm_61`) |
| Драйвер | `580.196.11` (модуль ядра та простір користувача) |
| Ядро | `7.2.15+kali-amd64` |
| Дистрибутив | Kali GNU/Linux Rolling 2026.3, glibc 2.43, GCC 16.2.0 |
| CUDA Toolkit (лише для контрольних тестів) | 12.6.3, `nvcc` V12.6.85 |
| REA/Ghidra | Ghidra 12.2 через REA; `libcuda.so.580.196.11`, SHA-256 `20ad440390dad2c5fd06c14e518990512a8e7b31f8b6add7bb1581832fd4d331` |

> Внутрішні структури RM змінюються між основними гілками драйвера. Якщо не зазначено інше, вважайте кожну таблицю чинною для **R580 / GP107**.

## Документація

| Файл | Призначення |
|---|---|
| [`01-cuInit-flow.md`](docs/01-cuInit-flow.md) | Шлях `cuInit`: виявлення RM-пристроїв, вузли та `ioctl` |
| [`02-cuMemAlloc-and-launch.md`](docs/02-cuMemAlloc-and-launch.md) | Виділення пам'яті через UVM і запуск GPU-ядра без `ioctl` під час самого launch |
| [`03-fpc-clean-room-probe.md`](docs/03-fpc-clean-room-probe.md) | FPC 3.2.2 як основа clean-room пробника, стани доказів і фіксація toolchain |
| [`04-bar-identity.md`](docs/04-bar-identity.md) | Свідки G0/G1: PCI identity проти `NV_ESC_CARD_INFO`, fail-closed для BAR0 |
| [`05-gp107-capability-matrix.md`](docs/05-gp107-capability-matrix.md) | Матриця можливостей GP107 за фактичним станом доказів |
| [`06-open-driver-landscape.md`](docs/06-open-driver-landscape.md) | Огляд відкритого стека Nouveau/Mesa/NVK/Rusticl для GP107 |
| [`07-next-research-direction.md`](docs/07-next-research-direction.md) | План досліджень подання команд RM і синхронізації GPU (E1–E6) |
| [`08-final-sprint-report.md`](docs/08-final-sprint-report.md) | Історичний підсумок пропрієтарних R580 RM-зондів; не є прийманням Nouveau/NVK |
| [`09-gp107-fifo-nonstall-source-audit.md`](docs/09-gp107-fifo-nonstall-source-audit.md) | Аудит вихідного коду FIFO/non-stall і план read-only трасування |
| [`10-open-driver-capability-identity.md`](docs/10-open-driver-capability-identity.md) | Дослідницький контракт identity-capability для відкритого драйвера лісп-машини |
| [`11-proprietary-shipped-artifact-abi-facts.md`](docs/11-proprietary-shipped-artifact-abi-facts.md) | REA-факти з `nvidia.ko` та пропрієтарного ICD без декомпільованого псевдокоду |
| [`12-nouveau-nvk-boot-witness.md`](docs/12-nouveau-nvk-boot-witness.md) | Шаблон одноразового boot-свідка Nouveau/NVK |
| [`13-nouveau-nvk-boot-witness-result.md`](docs/13-nouveau-nvk-boot-witness-result.md) | Фізичне Nouveau/NVK identity та Vulkan enumeration runtime-proven; GR TOP runlist 0, channel/event correlation лишається UNPROVEN (compute result — у docs/14) |
| [`14-nvk-vector-add-compute-result.md`](docs/14-nvk-vector-add-compute-result.md) | Результат clean-room NVK vector-add: фізичний compute-тест пройдено |
| [`15-rea-static-markers-nonstall-runlist-event.md`](docs/15-rea-static-markers-nonstall-runlist-event.md) | Статичні маркери non-stall, channel/runlist та event у пропрієтарному модулі |
| [`16-nvidia-settings-autostart-open-driver-fix.md`](docs/16-nvidia-settings-autostart-open-driver-fix.md) | Виправлення автозапуску NVIDIA Settings у відкритому boot |
| [`17-vulkan-compute-benchmark-open-vs-proprietary.md`](docs/17-vulkan-compute-benchmark-open-vs-proprietary.md) | Історичний NVK ↔ NVIDIA R580 A/B до reliability fixes у docs/18; не є поточним acceptance baseline |
| [`18-procedural-deviation-and-benchmark-reliability.md`](docs/18-procedural-deviation-and-benchmark-reliability.md) | Процедурне відхилення, надійність вимірювань і межі evidence; старий A/B у docs/17 лишається історичним |
| [`19-rea-icd-boundary-and-memory-controls.md`](docs/19-rea-icd-boundary-and-memory-controls.md) | Статичні REA-факти про межу proprietary ICD та RM memory/submit controls; не доводить runtime memory path |
| [`20-reliability-baseline-proprietary.md`](docs/20-reliability-baseline-proprietary.md) | Надійна NVIDIA R580 HOST_VISIBLE/HOST_COHERENT baseline після виправлень harness; не VRAM bandwidth і не NVK A/B |
| [`21-proprietary-performance-matrix.md`](docs/21-proprietary-performance-matrix.md) | 108 proprietary NVIDIA HOST_VISIBLE/HOST_COHERENT points для workgroup × submit batching; не VRAM bandwidth і не NVK A/B |
| [`22-device-local-transfer-and-compute-phases.md`](docs/22-device-local-transfer-and-compute-phases.md) | DEVICE_LOCAL staging/compute/readback; попередні результати NOT ACCEPTED, виправлений код очікує build, validation та physical rerun |
| [`23-rea-p1-function-level-memory-channel-maps.md`](docs/23-rea-p1-function-level-memory-channel-maps.md) | Цільовий R580 UVM→RM RE: function-level memory/VA та channel/submit maps з Evidence ID; memory class, BAR1/VA, notifier/fence lifecycle лишаються UNPROVEN |
| [`24-rea-p1-rm-dispatch-window.md`](docs/24-rea-p1-rm-dispatch-window.md) | Вузьке Rizin-вікно RM dispatch у `nvidia.ko`: адреси, xrefs і межі; не causal proof NVK/NVIDIA performance gap |
| [`25-rea-p1-uvm-caller-map.md`](docs/25-rea-p1-uvm-caller-map.md) | Call-site карти `nvUvmInterfaceMemory*`/`Channel*` у shipped `nvidia-uvm.ko`; runlist, notifier, RM class і BOOT0 лишаються UNPROVEN |
| [`26-rea-p1-uvm-alloc-enum-and-alignment.md`](docs/26-rea-p1-uvm-alloc-enum-and-alignment.md) | Enum-розгалуження `uvm_rm_mem_alloc` і виправлення disalignment у `channel_pool_add`; RM-семантика лишається UNPROVEN |
| [`27-rea-p1-uvm-object-field-aliasing.md`](docs/27-rea-p1-uvm-object-field-aliasing.md) | Offset `+0x1e0` має різні базові об'єкти в `nvidia-uvm.ko`; RM-handle/feature-flag лишаються UNPROVEN |
| [`28-rea-p1-uvm-channel-manager-callers.md`](docs/28-rea-p1-uvm-channel-manager-callers.md) | 5 call-site `uvm_channel_manager_create`: `rdi=gpu`, `rsi=&gpu+0x19f8` (тип уточнено в docs/34–35); RM-семантика лишається UNPROVEN |
| [`29-userspace-capability-driver.md`](docs/29-userspace-capability-driver.md) | C11 sysfs identity + gated C/ASM MMIO API; фізичний MMIO NOT AUTHORIZED / NOT RUN |
| [`30-userspace-capability-ledger.md`](docs/30-userspace-capability-ledger.md) | PCI config-header і capability ledger; software gate ≠ owner approval, RM/BOOT0 UNPROVEN |
| [`31-x86-64-assembly-slice.md`](docs/31-x86-64-assembly-slice.md) | Власний x86-64 read-only asm-примітив з еквівалентністю до C; не release, hardware MMIO NOT_RUN |
| [`tests/nvk-gp107-vector-add/README.md`](tests/nvk-gp107-vector-add/README.md) | NVK GP107 vector-add harness: compile-only CI, fail-closed gates; фізичний GPU тест NOT_RUN |
| [`32-freepascal-primary-slice.md`](docs/32-freepascal-primary-slice.md) | Free Pascal 3.2.2 як основна реалізація; C/asm лишаються еталонами, hardware MMIO NOT_RUN |
| [`33-asm-first-target-contract.md`](docs/33-asm-first-target-contract.md) | opcode-послідовність як авторитетний артефакт під залізо власника; Pascal/C — обгортка/oracle, не реліз |
| [`34-rea-p1-parent-object-and-test-context.md`](docs/34-rea-p1-parent-object-and-test-context.md) | батько з `g_uvm_global+0x28`, чотири call-site в `uvm_test_channel_sanity`; typed-ланцюг уточнено в docs/35 |
| [`35-rea-p1-btf-type-proof.md`](docs/35-rea-p1-btf-type-proof.md) | BTF shipped-артефакта доводить `parent_gpus → uvm_parent_gpu_t → gpus → uvm_gpu_t → channel_manager`; роль `rdi` у гілці `r8==0` — UUID-джерело; caller-и див. docs/37 |
| [`36-r580-artifact-pairing.md`](docs/36-r580-artifact-pairing.md) | `runtime-proven` pairing REA-тарґета `81b21527…` зі встановленим і завантаженим `nvidia_uvm` через version/srcversion/Build ID; без MMIO й vendor source |
| [`37-rea-p1-add-gpu-call-sites.md`](docs/37-rea-p1-add-gpu-call-sites.md) | `statically proven`: рівно два прямі `call add_gpu` — `0x0801eb42` і `0x0801ebf7` в `uvm_gpu_retain_by_uuid`; `rdi` = UUID-джерело, `r8` = база `parent->gpus[]`; хибні адреси явно retracted |
| [`38-rea-p1-register-gpu-uuid-chain.md`](docs/38-rea-p1-register-gpu-uuid-chain.md) | `statically proven`: ланцюг ioctl → `uvm_va_space_register_gpu` → `uvm_gpu_retain_by_uuid` → `add_gpu`; UUID = перше поле ioctl-параметра; походження в userspace / `BDF ↔ RM gpu_id` — `UNPROVEN` |
| [`39-gp107-nouveau-firmware-dependency-map.md`](docs/39-gp107-nouveau-firmware-dependency-map.md) | Pinned Nouveau source/WHENCE map for GP107 FECS/GPCCS, ACR, SEC2, NVDEC firmware, shared symlink closure and Free/Compatibility licensing boundary; source-only, not H170 runtime evidence |
| [`40-rea-p1-gpu-info-uuid-direction.md`](docs/40-rea-p1-gpu-info-uuid-direction.md) | `statically proven`: UUID — вхідний аргумент `nvUvmInterfaceGetGpuInfo`, далі forwarded у `rm_gpu_ops_get_gpu_info` → `_nv046828rm`; гіпотеза про генерацію UUID цим інтерфейсом `retracted`; `BDF ↔ RM gpu_id` — `UNPROVEN` |
| [`41-rea-p1-libcuda-userspace-uuid-source.md`](docs/41-rea-p1-libcuda-userspace-uuid-source.md) | `statically proven`: UUID для `UVM_REGISTER_GPU` і `cuDeviceGetUuid` читається з `device+0xc06` у shipped `libcuda`; кінцевий виробник поля й `BDF ↔ RM gpu_id` — `UNPROVEN`; хибна чернеткова мапа — `retracted observation` |
| [`42-local-toolchain-and-remaining-targets.md`](docs/42-local-toolchain-and-remaining-targets.md) | три смуги робіт (відкритий стек / runtime-спостереження / статичний RE), ліцензійний gate, таблиця «ціль → питання → інструмент» і порядок дій для #61, #62, E1–E6, #28, #5, #18 |
| [`48-gp107-open-stack-status-2026-11.md`](docs/48-gp107-open-stack-status-2026-11.md) | датований стан відкритого стеку на Pascal: NVK/Zink, KMS, reclocking, відео, compute; регресія atomic на GP107 (2026-11-02 → фікс `ed7fb901fce3` 2026-11-25) і що це змінює для релізу |
| [`54-open-driver-gp107-atomic-fix-audit.md`](docs/54-open-driver-gp107-atomic-fix-audit.md) | `statically proven`: публічний фікс `ed7fb901fce3` існує в mainline й додає окремий atomic-шлях Nouveau; для GP107 це найближчий відкритий fix; чи є він у ядрі власника — `UNKNOWN`; скрипт `check-nouveau-atomic-fix.py`, без пропрієтарних бінарників і без runtime |
| [`55-windows-reverse-scope-and-artifacts.md`](docs/55-windows-reverse-scope-and-artifacts.md) | письмовий дозвіл власника на статичний реверс Windows-бінарників саме цієї машини; активний драйвер `32.0.15.8278`, точні SHA-256 `nvcuda64.dll` / `nvlddmkm.sys` / `nvwgf2umx.dll`, межі без ioctl/GPU/release |
| [`56-windows-nvcuda64-uuid-writer-dataflow.md`](docs/56-windows-nvcuda64-uuid-writer-dataflow.md) | `statically proven`: Writer A копіює 16 байт із `arg3+0x1f8+i*0x198` у `device+0xc06`; Writer B — із `arg1+0x481` у `device+0xc27`; `arg3` — об'єкт `0x28f8` через `[iface+0xc8]`; тип байт і BDF↔RM — `UNPROVEN`, runtime `NOT RUN` |
| [`57-windows-cudevicegetuuid-chain.md`](docs/57-windows-cudevicegetuuid-chain.md) | `statically proven`: `cuDeviceGetUuid` → `0x180048780` → таблиця `[0x182002520+dev*8+0x328]` → `device+0xc06`; `cuDeviceGetUuid_v2` ставить `r8b=1` і бере `+0xc27` за прапорцем `+0x5e49`; походження байт і BDF↔RM — `UNPROVEN` |
| [`58-windows-nvcuda64-dxgdmal-init-chain.md`](docs/58-windows-nvcuda64-dxgdmal-init-chain.md) | `statically proven`: `[iface+0xc8]` = `dxgdmalGetAdapterCallbacks` з окремого `nvdxgdmal64.dll`; `[desc+0x10]` → `table[0x18]` = `0x180005540` → `D3DKMTQueryAdapterInfo`; фільтр `0x10de`/`'NVDA'`; точне поле 16 байт, BDF↔RM і хто пише таблицю пристроїв — `UNPROVEN` |
| [`59-windows-adapter-private-field-to-uuid-writers.md`](docs/59-windows-adapter-private-field-to-uuid-writers.md) | `statically proven`: `QueryAdapterInfo(type=0xc115)` → `private+0x1442+i*0x10` → `object+0x1f8+i*0x198` → Writer A → `device+0xc06`; поле `private+0xc095/+0xc0a5` → `object+0xa0/+0xb0` — окреме; тотожність 16 байт як UUID, Writer B source, BDF↔RM — `UNPROVEN` |
| [`60-windows-writer-b-method-table-and-query-wrapper.md`](docs/60-windows-writer-b-method-table-and-query-wrapper.md) | `statically proven`: Writer B = слот `+0x6c98`, інсталюється `0x18036bb70`; джерело `rdi+0x470..+0x481`; `D3DKMT_QUERYADAPTERINFO` — 0x14-байтний блок; Writer A викликається тільки з `0x180409f50`; походження `rdi`, глобальна таблиця пристроїв і тотожність UUID — `UNPROVEN` |
| [`61-windows-device-table-publisher.md`](docs/61-windows-device-table-publisher.md) | `statically proven`: `0x180208bf0` пише `[0x182002848+idx*8]` і лічильник `[0x182002a48]`, які читає `cuDeviceGetUuid`; два callers із `&0x182004420`; вузли зі списку `[state+0x2c8]` через `[+0x73a8]`; тотожність із об'єктами Writer A/B, secondary-лічильник і UUID — `UNPROVEN` |
| [`62-windows-device-allocator-and-writer-b-caller.md`](docs/62-windows-device-allocator-and-writer-b-caller.md) | `statically proven`: `0x180204930` алокує об'єкт `0x73b8`, вставляє його в `[state+0x2c8]`/`+0x73a8`, викликає Writer B через `[object+0x6c98]` і повертає об'єкт через out-_param; Writer A пише в той самий об'єкт; рівність state з глобальним `0x182004420` і походження 16 байт — `UNPROVEN` |
| [`63-gp107-vpstate20-offline-decoder.md`](docs/63-gp107-vpstate20-offline-decoder.md) | незалежний офлайновий BIT → PERF v2 → VPState locator + GP107 VPState 2.0 decoder; synthetic tests, без GPU/ROM acquisition |
| [`50-windows-uvm-ioctl-map-and-uuid-payload.md`](docs/50-windows-uvm-ioctl-map-and-uuid-payload.md) | `statically proven`: 58 викликів `DeviceIoControl`-helperа, 27 унікальних IOCTL-кодів, 3× `0x22e034` з 16-байтним полем за офсетом `+8` 40-байтного input; тотожність поля з `CUuuid` і відповідність `UVM_REGISTER_GPU` — `UNPROVEN`; інструментобуд Chocolatey Portable 2.7.5 + Python 3.12.10 + pefile/capstone; без release/tag |
| [`43-gp107-nonstall-mainline-indexing.md`](docs/43-gp107-nonstall-mainline-indexing.md) | Pinned Linux master source chain: GP107 global non-stall event index versus per-runlist user-channel ID; nonzero runlist risk remains conditional, H170 user-channel correlation UNPROVEN |
| [`44-open-stack-capability-matrix.md`](docs/44-open-stack-capability-matrix.md) | evidence-backed попередньо заповнена матриця Nouveau/NVK: зовнішній GP107 witness, bounded compute PASS, межі H170 та WSM acceptance |
| [`45-windows-uvm-uuid-comparison.md`](docs/45-windows-uvm-uuid-comparison.md) | Windows-внесок у звірку: `nvcuda64.dll` (`af853a5b…`), `\\.\UVMLiteController` → `DeviceIoControl`, ті ж зсуви `+0xc06`/`+0xc27`, writer-и `0x1804096ef`/`0x18036d645`; Windows nr, payload і початкове джерело UUID — `UNPROVEN`; без release/tag |
| [`46-e1-trace-recipe.md`](docs/46-e1-trace-recipe.md) | E1: готові команди read-only трасування та формат таблиці, яку вони мають дати |
| [`47-gp107-hardware-verification-report.md`](docs/47-gp107-hardware-verification-report.md) | `runtime-proven` read-only звірка GP107 (`10de:1c82`, драйвер `32.0.15.8278`, UUID `GPU-9fe…`), інструментобуд Rizin 0.9.1 + REA Ghidra 12.2 доступні, статичні гейти green; зв'язок UUID з `device+0xc06` і `BDF ↔ RM gpu_id` — `UNPROVEN`; без tag/release |
| [`49-rea-p1-channel-context-notifier-direction.md`](docs/49-rea-p1-channel-context-notifier-direction.md) | source audit channel/context/notifier у shipped `nvidia.ko`/`nvidia-uvm.ko`: `+0x19f8` = `gpu->channel_manager` (BTF), ланцюг `nvUvmInterfaceChannelAllocate → rm_gpu_ops_channel_allocate → _nv046796rm` з гейтом `[rdi+0x10] ∈ {2,3}`; context і notifier — набір RM-імен без прив'язки; RM class id, notifier-індекс, runtime — `UNPROVEN` |
| [`52-rea-p1-docs49-source-audit.md`](docs/52-rea-p1-docs49-source-audit.md) | аудит `docs/49` за артефактами: 38 тверджень — 28 `supported`, 7 `overstated`, 3 хибні, 0 неперевірюваних; жодного статусу `docs/05` не підвищено |
| [`ioctl-map.md`](docs/ioctl-map.md) | Зведений довідник `ioctl` та команд RM |

Документація експериментів:

- [`experiments/nvk-compute-smoke/README.md`](experiments/nvk-compute-smoke/README.md) — функціональна перевірка NVK vector-add.
- [`experiments/vk-compute-bench/README.md`](experiments/vk-compute-bench/README.md) — відтворюваний Vulkan compute-бенчмарк для обох ICD.

Сирі логи, знімки стану системи, JSON-докази та SHA-256 маніфести зберігаються в `evidence/` й каталогах `experiments/*/artifacts*/`. Їхній вміст не перекладається: це першоджерела, які мають залишатися точними для повторної перевірки.

## Структура репозиторію

- `docs/` — дослідницькі документи та зведені довідники.
- `evidence/nouveau-20261127/` — сирі логи boot-свідка та SHA-256 маніфести.
- `evidence/rea-20261127/` — JSON-пакети доказів REA.
- `evidence/windows-20261128/` — власні нотатки, команди Rizin та `pe_ioctl_audit.json` для Windows-звірки (docs/45, docs/48); бінарники виробника не зберігаються.
- `experiments/nvk-compute-smoke/` — функціональний NVK compute harness і його артефакти.
- `experiments/vk-compute-bench/` — порівняльний Vulkan compute harness і його артефакти.
- `probes/` — незалежний C-пробник без `libcuda`.
- `pascal/` — clean-room пробники Free Pascal та описи ABI.
- `scripts/` — збір свідків, декодування `ioctl` і fail-closed гейти.

## Швидкий старт

```bash
make -C probes
sudo ./probes/01_min_cuinit          # або запустити користувачем із групи video
echo 0xc90046c8 | python3 scripts/decode_ioctl.py

make test                            # FPC 3.2.2 pin + static ELF + runtime-свідки трьох пробників
make test-valid-cards-static         # лише fail-closed source guard; без FPC/GPU/RM
make gate-root                       # необов'язковий root-свідок: mmap EINVAL, BOOT0 UNPROVEN
sudo ./pascal/02_bar_identity        # ручний root-свідок
```

## Методика та перевірка

1. **Статичний аналіз:** REA/Ghidra 12.2 дослідив публічні експорти `libcuda.so.580.196.11`. Зафіксовано потоки керування, графи викликів, числові константи й розкладки структур. Ghidra-псевдокод не публікується: два короткі фрагменти вилучено з JSON-доказів 23 грудня 2026 року.
2. **Динамічний аналіз:** мінімальні програми з `dlopen`/`dlsym` викликали `cuInit`, `cuMemAlloc_v2`, `cuLaunchKernel` і `cuMemFree_v2` під `strace`; додатковий перехоплювач `LD_PRELOAD` виводив слова параметрів RM. Він виявив точний ланцюжок `GPU_ATTACH_IDS` → `NV01_DEVICE_0` → `NV20_SUBDEVICE_0`; `03_rm_arch_info.pas` відтворює його незалежно.
3. **Перехресна звірка:** константи перевірено за публічними заголовками драйвера (`nv-ioctl-numbers.h`, `nv-ioctl.h`, `nv_escape.h`, `uvm_ioctl.h`, `ctrl2080*.h`) з відповідного дерева вихідного коду `580.196.11`.
4. **Стани доказів:** кожне твердження має позначку `statically proven`, `runtime-proven` або `string-only`; якщо регістр недоступний для читання, він залишається `UNPROVEN`, а не виводиться з текстового рядка.

## Межа PREEMPT_RT

**Це не рішення проблеми PREEMPT_RT і не свідок сумісності пропрієтарного NVIDIA-стеку з PREEMPT_RT.** Репозиторій картує ABI/протокол R580 для GP107; модель блокувань усередині `nvidia.ko` та `nvidia-uvm.ko` лишається окремою темою дослідження.

Артефакти підтверджують лише таке:

- У записах ядра — `PREEMPT_DYNAMIC`, а не `PREEMPT_RT` (`evidence/nouveau-20261127/00-status.txt:2`).
- Збірка модулів у збереженому журналі використала `IGNORE_PREEMPT_RT_PRESENCE=1` (`evidence/driver-pairing-20261128/artifact-pairing.txt:134`). Це прапорець обходу перевірки присутності PREEMPT_RT, а не доказ безпечної роботи під RT-ядром.
- `evidence/rea-20261128/btf-uvm-type-layout.txt` для `nvidia-uvm.ko` (SHA-256 `81b21527017a096f8276e7b93d04e82a414d03ac3b6a0831f9acba3a4ac488b6`) фіксує сирі BTF-поля `uvm_mutex_t`, `uvm_spinlock_t` і `uvm_spinlock_irqsave_t`. Це факти розкладки типів; у репозиторії немає аналізу контексту взяття цих блокувань, перетворення на `rt_mutex` або виправлення випадків сну в atomic-контексті.
- Пошук у відстежуваних файлах (`git grep -n -I 'scheduling while atomic'`) не дає жодного збігу; немає також witness успішного запуску цих модулів під ядром `PREEMPT_RT`.

Відкриті шляхи — обхід перевірки присутності PREEMPT_RT під збірку, Nouveau/NVK, майбутній драйвер на Rust або гібридна конфігурація з iGPU — потребують власних witness. Жоден із них не є прийнятим тут як RT-рішення.

У репозиторії немає дослівно відтвореного вихідного коду NVIDIA або Ghidra-псевдокоду. Із `evidence/rea-20261127/evidence-nvidia-icd-dispatch.json` та `evidence/rea-20261127/evidence-nvidia-ko-memory-controls.json` вилучено два поля `normalized_result.pseudocode` (по 400 символів кожне); усі інші записи та поля доказів збережено.

## Мовна політика документації

Українська є основною мовою документації, пояснень, висновків і назв розділів. Без перекладу залишаються назви API та ABI, ідентифікатори, символи драйвера, команди, шляхи, фрагменти вихідного коду, власні назви проєктів і точні машинні повідомлення. Сирі журнали та артефакти доказів не редагуються й не локалізуються, щоб не змінювати першоджерела. Назви файлів документації збережено для сумісності посилань.

## Юридичні примітки та межі

- Власні C і Free Pascal пробники написано незалежно. Докази поєднують спостережувану поведінку, опубліковані факти ABI та статичний аналіз REA/Ghidra. Публічні JSON-докази зберігають таблиці, адреси, графи викликів, assembly-метадані й обмеження, але не декомпіляторний псевдокод, вихідний код або двійкові файли NVIDIA.
- Власні текст і код репозиторію поширюються під **ВОЛЬНОСТЯМИ**; їхній канонічний текст наведено у [LICENSE](LICENSE). Заголовки драйвера NVIDIA використовувалися лише як довідка для числових констант і розкладок ABI; вони не поширюються разом із цим репозиторієм.
- NVIDIA, CUDA та GeForce — торговельні марки NVIDIA Corporation. Проєкт не пов'язаний із NVIDIA та не схвалений нею.

## Що не є метою проєкту

- Повторна реалізація Resource Manager, UVM або API драйвера CUDA.
- Підтримка архітектур, відмінних від Pascal GP107 (хоча більшість номерів escape-команд спільні між гілками драйвера).
- Обхід механізмів безпеки драйвера, перевірки підпису чи контролю доступу.


## Ліцензія та походження дослідницьких матеріалів

Канонічний текст у [LICENSE](LICENSE) — п'ять речень ВОЛЬНОСТЕЙ. Він виражає свободу користування, вивчення, зміни й творення нового, пам'ятання про волю іншого, недопущення панування над наступниками та прагнення залишати більше можливостей і менше залежності.

**Авторська робота власника — під ВОЛЬНОСТЯМИ; чужа — під її власною ліцензією.** Upstream, форки, дзеркала, імпортовані дерева, бібліотеки, залежності, сторонні тексти, дані, моделі, медіа та інші запозичення зберігають свої LICENSE, COPYING, NOTICE, SPDX, copyright й атрибуцію. Сам факт розміщення в нашому репозиторії не змінює походження.

Переваги ВОЛЬНОСТЕЙ — коротка людяна форма, простота ознайомлення, свобода досліджувати й творити, взаємність волі, рівність автора й отримувача перед принципом, свобода наступників і орієнтир на меншу залежність. Усе сказано в самому LICENSE; не приписуйте йому положень, яких у ньому немає.

Повна політика для агентів і provenance-межі: [LICENSING-POLICY.md](https://github.com/juv4uk/pravda/blob/master/docs/LICENSING-POLICY.md).


## Ліцензія та походження

**Авторство.** Авторська робота в цьому репозиторії є виключно роботою AHAPXICT. Автор не дозволяє применшувати його внесок у розвиток наук і технологій або приписувати його роботу машині чи іншій людині.

**Authorship.** The authored work in this repository is solely the work of AHAPXICT. The author does not permit belittling this contribution to science and technology, or attributing the work to a machine or to another person.

**Машини не є суб'єктами авторства.** AI-модель, агент або програмний інструмент не має суб'єктності й не може бути автором чи співавтором. Його назва в історичному Git trailer `Co-authored-by` не створює авторства, частки авторства або прав на твір. Авторська робота власника — робота AHAPXICT; інструменти є лише засобами її створення.

Авторська робота AHAPXICT у цьому репозиторії — під **ВОЛЬНОСТЯМИ** ([LICENSE](LICENSE)). Чужі роботи, upstream, форки, vendor, submodule, SDK, залежності, дані, моделі, firmware та медіа зберігають власні ліцензії, права, attribution і NOTICE. Кореневий LICENSE не перелицензовує автоматично все дерево.

Переваги ВОЛЬНОСТЕЙ: свобода користування, вивчення, зміни й творення нового; взаємність волі; симетрія автора й користувача; недопущення влади над наступником; орієнтир на більше можливостей і меншу залежність; лаконічність і людська зрозумілість. Усе сказано в самому LICENSE.

Не називай ВОЛЬНОСТІ MIT/GPL/Apache, copyleft, public domain, OSI-approved або стандартним SPDX ID. Не домислюй патентні права, warranties, liability, termination, sublicensing, source disclosure, share-alike чи галузеві заборони. Не переносити VEPL/HFL-чернетки в чинні умови. Не змінюй LICENSE/VOLNOSTI.md без прямого рішення власника.

NVIDIA firmware/microcode, hardware dumps, upstream reverse-engineering sources, third-party drivers and binaries keep their own licenses, notices and legal restrictions. Do not assume root LICENSE grants redistribution rights.

Повні правила для агентів, переваг і provenance: [політика ВОЛЬНОСТЕЙ](https://github.com/juv4uk/pravda/blob/master/docs/LICENSING-POLICY.md).

Власник відкликав машинну атрибуцію, зафіксовану в історичних трейлерах. Самі старі повідомлення комітів поки не переписані; підтверджені записи наведено в [заяві власника для цього репозиторію](docs/AUTHORSHIP-ATTRIBUTION-CORRECTION-2026-12-23.md) та [центральному реєстрі](https://github.com/juv4uk/pravda/blob/master/docs/AUTHORSHIP-CORRECTIONS-2026-12-23.md).
