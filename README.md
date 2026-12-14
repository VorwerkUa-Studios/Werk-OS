<div align="center">

<img src="assets/branding/werkos-wallpaper.jpg" alt="WerkOS Logo" width="140" />

# WerkOS

**Швидкий, легкий та захищений дистрибутив на базі Void Linux для ігор і щоденної роботи**

[![Validate WerkOS Repo](https://github.com/VorwerkUa-Studios/WerkOS/actions/workflows/ci-validate.yml/badge.svg)](https://github.com/VorwerkUa-Studios/WerkOS/actions/workflows/ci-validate.yml)
![Void Linux Base](https://img.shields.io/badge/Base-Void%20Linux%20(glibc%20%2B%20runit)-478061?style=flat)
![Kernel](https://img.shields.io/badge/Kernel-Linux%207.3.8%20Upstream-f5b027?style=flat)
![License](https://img.shields.io/badge/License-MIT-blue?style=flat)

</div>

---

## Про систему

**WerkOS** поєднує мінімалізм і швидкість **Void Linux (`glibc` + `runit` + `xbps`)** з готовим ігровим стеком, посиленим захистом даних та знайомим **Windows-подібним інтерфейсом** у темних тонах із золотисто-бурштиновим акцентом.

Система побудована як **overlay-репозиторій над офіційним Void Linux**: базові пакети беруться безпосередньо з перевірених дзеркал Void, а WerkOS додає оптимізоване чисте ядро, ігрові інструменти, конфігурації безпеки, інсталятор із шифруванням та фірмову оболонку робочого столу.

Повна інструкція для Ventoy USB, перевірки ISO, BIOS/UEFI встановлення та першого запуску:

- [Українська версія](./INSTALL.uk.md)
- [English version](./INSTALL.md)

---

## Основні переваги

| Напрямок | Що реалізовано в WerkOS |
| :--- | :--- |
| **Кастомне ядро** | Linux **7.3.8** з `kernel.org` без сторонніх патчів, із вибраними WerkOS опціями: `PREEMPT_LAZY`, `1000 Hz`, `ntsync`, `sched_ext` (`scx_lavd`), `MGLRU` і модулем BBR. Можна зібрати ISO зі стандартним ядром Void. |
| **Ігровий стек** | `Gamescope`, `GameMode`, `MangoHud`, `Vulkan/Mesa`, `multilib`, опційний низьколатентний PipeWire, `ZRAM (zstd)` та правила I/O scheduler для поширених NVMe/SATA пристроїв. Приріст FPS не заявляється без вимірювань на конкретному обладнанні. |
| **Шифрування та приватність** | Повне шифрування диска **LUKS2 (Argon2id)**, `Btrfs (zstd:3)` зі знімками (`werkos-snapshot`) і `@games (nodatacow)`, `nftables`, `dnscrypt-proxy`, рандомізація Wi-Fi MAC, `AppArmor + Landlock`, без core dumps. |
| **Універсальність заліза** | Сумісність зі старими й новими CPU (`x86_64` + автовибір шифру AES-NI / Adiantum), BIOS із GRUB та UEFI із systemd-boot і підписаними UKI; UEFI dual boot не стискає Windows-розділи й не форматує ESP. |
| **Моніторинг і RGB** | Вкладки Control Center показують CPU, RAM, Swap, відеокарту, диск і температури; яскравість екрана керується через `brightnessctl`, а сумісні RGB-пристрої — через простий інтерфейс OpenRGB із готовими кольорами, режимами й кнопкою вимкнення. |
| **Системний акцент** | Колірне колесо в Control Center змінює один акцент для GTK, Waybar, Fuzzel, Mako, Foot, Tint2, Openbox/Labwc і виділень вікон; вибір зберігається в профілі користувача. |
| **Легкий інтерфейс** | **Labwc (Wayland)** із підтримкою VRR/tearing + резервна сесія **Openbox (X11)** для старих GPU NVIDIA. Нижня панель у стилі Windows має кнопку «Пуск», закріплені термінал/файли, відкриті вікна, іконки звуку/мережі/батареї та дворядковий годинник: час зверху, дата знизу. |

---

## Детальніше про стек

### Ігрова оптимізація без зайвої ваги
- **Легка основа:** `runit` керує системними службами без systemd; набір служб налаштований під desktop та ігри.
- **Сумісність Wine / Proton:** `ntsync` у кастомному ядрі, `vm.max_map_count = 2147483642` і високий ліміт відкритих файлів (524288 soft / 1048576 hard). Необов'язкові низькорівневі kernel tweaks не примусово застосовуються глобально.
- **Зручний запуск ігор:** `werkos-game <команда>` вмикає GameMode, якщо він дозволений у Control Center; MangoHud додається лише коли його перемикач увімкнений. Для Steam: `werkos-game %command%` у Launch Options. Для мережі, Bluetooth та аудіо додані tray-аплети й `pavucontrol`.
- **Тимчасовий ігровий профіль:** `werkos-game --temporary %command%` тимчасово перемикає профіль живлення на `performance` лише на час процесу гри й відновлює попередній профіль після завершення. Кнопка ігрового пресета в Control Center навмисно зберігає режим до наступної ручної зміни.
- **Центр керування WerkOS:** окремі перемикачі для GameMode, MangoHud, планувальника й аудіозатримки, DNSCrypt, Wi-Fi MAC, firewall, AppArmor, обмежень ядра, core dumps і знімків перед оновленням. Ігрові пресети не змінюють захист чи приватність; зміна AppArmor потребує перезапуску.

### Опційні мультимедійні залежності
Щоб не збільшувати базову систему та ISO, GTK4/Libadwaita, GStreamer і підтримка віртуальної камери не встановлюються за замовчуванням. За потреби їх можна встановити окремо:

```sh
sudo werkos-multimedia-setup
```

Команда встановлює системні мультимедійні пакети з Void через XBPS. Якщо для активного ядра є заголовки, вона також встановлює `v4l2loopback` через DKMS і перевіряє наявність зібраного модуля. Вона не встановлює сторонні програми, не завантажує модуль автоматично й не встановлює драйвер NVIDIA. Якщо заголовків ядра немає, команда попередить, що віртуальна камера не буде готова.

### Безпека даних без поломки ігор
- **Шифрування диска:** інсталятор автоматично визначає наявність апаратного AES-NI — на сучасних CPU використовується `aes-xts-plain64`, на старіших без AES-NI — `xchacha12,aes-adiantum-plain64`.
- **Пам'ять без витоку секретів:** замість дискового swap використовується стиснутий **ZRAM** у RAM, а збереження дампів пам'яті (`core dumps`) вимкнено.
- **Мережева приватність:** фаєрвол `nftables` блокує вхідний трафік за замовчуванням, а звичайні DNS-запити проходять через DNSCrypt/Quad9 без EDNS Client Subnet. Bootstrap-запити для оновлення підписаного списку резолверів використовують звичайний DNS; DNSCrypt не приховує публічну IP-адресу. `NetworkManager` рандомізує Wi-Fi MAC і не виконує фонові connectivity-перевірки.
- **Оновлення та відновлення:** `sudo werkos-update` перед оновленням створює Btrfs-знімки root і home та архів поточного `/boot`. Поки немає опублікованого підписаного віддаленого XBPS-репозиторію WerkOS, ця команда оновлює пакети з налаштованих Void-репозиторіїв; свіжі версії власних пакетів WerkOS доставляються новою збіркою ISO.
- **Відновлення системи:** щоб повернути системний root і `/boot`, завантажтеся з Live ISO WerkOS, розблокуйте LUKS-розділ і змонтуйте top-level Btrfs (не `@`) перед вибором знімка:

  ```sh
  sudo cryptsetup open /dev/disk/by-uuid/<LUKS_UUID> werkos_restore
  sudo mkdir -p /mnt/werkos-top
  sudo mount -o subvolid=5 /dev/mapper/werkos_restore /mnt/werkos-top
  sudo ls /mnt/werkos-top/@snapshots
  sudo awk '$2 == "/boot" { print $1 }' /mnt/werkos-top/@snapshots/<snapshot-name>/root/etc/fstab
  sudo mkdir -p /mnt/werkos-boot
  sudo mount /dev/disk/by-uuid/<BOOT_UUID> /mnt/werkos-boot
  sudo werkos-snapshot restore <snapshot-name> /mnt/werkos-top /mnt/werkos-boot
  ```

  Використовуйте версію Live ISO з підтримкою цієї команди; старі знімки без `boot.tar` відновити нею не можна. Вкажіть LUKS UUID системного розділу та UUID `/boot` із `etc/fstab` вибраного знімка (команда `awk` покаже його разом із префіксом `UUID=`). Відновлення працює лише офлайн, звіряє UUID перед записом і вимагає наявності `@home` та `@games`. Воно відновлює `@` і накладає збережені файли `/boot`, але не видаляє файли новіших версій і не змінює ESP. Якщо завантажувач показує кілька версій ядра, виберіть ту, що відповідає відновленій системі. Попередній root зберігається в `@.werkos-pre-restore-*`, а копія попереднього `/boot` — у сусідньому `@.werkos-pre-restore-*-boot`; не видаляйте їх, доки не перевірите завантаження. `/home` та `/var/lib/games` не відновлюються і не перезаписуються.

### Secure Boot і dual boot (UEFI)
- UEFI-встановлення використовує `systemd-boot` і UKI (`dracut-uefi`): kernel, initramfs і командний рядок об’єднані в EFI-файл. BIOS-встановлення залишається на GRUB.
- Інсталятор пропонує повне очищення диска або dual boot. Dual boot працює лише в уже наявному нерозподіленому просторі (мінімум 66 GiB): він не стискає NTFS і не форматує ESP. Спочатку звільніть місце засобами Windows або іншої ОС; виберіть ESP, де розміщений її завантажувач. systemd-boot знаходить Windows Boot Manager на спільному ESP.
- Після інсталяції тримайте Secure Boot вимкненим, доки не підпишете завантажувач і UKI. Не очищайте й не замінюйте firmware keys без резервної копії та способу відновлення. Приклад для системи x86_64:

  ```sh
  sudo sbctl create-keys
  sudo sbctl sign -s /boot/efi/EFI/systemd/systemd-bootx64.efi
  for uki in /boot/EFI/Linux/*.efi; do
      [ -f "$uki" ] || continue
      sudo sbctl sign -s "$uki"
  done
  sudo sbctl enroll-keys --microsoft --firmware-builtin
  ```

  `--microsoft` зберігає довіру до стандартних підписаних завантажувачів Windows; `--firmware-builtin` додає ключі, які firmware надає як вбудовані. Це не гарантує збереження довільних OEM, корпоративних чи сторонніх ключів. Перевірте список ключів і процедуру відновлення виробника до enrollment.
- Якщо встановлено NVIDIA або інші DKMS-модулі: після створення sbctl keys виконайте `sudo werkos-secureboot configure-dkms`, а потім перебудуйте/перевстановіть наявні DKMS-модулі. Нові DKMS-збірки підписуватимуться ключем WerkOS; непідписані модулі можуть бути відхилені ядром під Secure Boot.
- Secure Boot перевіряє цілісність завантажувача та UKI до запуску ОС; він не шифрує диск, не приховує IP чи особу й сам по собі не підвищує FPS. Після змін firmware keys Windows може перестати завантажуватись, якщо Microsoft keys не включено.

### Інтерфейс у стилі Windows (`WerkOS-Amber`)
- **Нижня панель (`Waybar` на Wayland / `tint2` на X11):** кнопка **«Пуск»** із логотипом WerkOS зліва, закріплені термінал і файловий менеджер (`pcmanfm-qt`), панель відкритих вікон, системний трей і годинник справа.
- **Звичні гарячі клавіші:**

| Комбінація | Дія |
| :--- | :--- |
| `Win + D` | Меню «Пуск» / пошук програм (`Fuzzel`) |
| `Win + Enter` | Відкрити термінал (`Foot`) |
| `Win + E` | Відкрити файловий менеджер |
| `Win + L` | Заблокувати екран |
| `Win + Стрілки` | Розгорнути / згорнути / прикріпити вікно зліва чи справа |
| `Alt + F4` або `Win + Q` | Закрити активне вікно |
| `Print` | Скріншот виділеної області в буфер обміну |

---

## Збірка та встановлення

> Для компіляції `.xbps`-пакетів і створення Live ISO потрібне Linux-середовище (Void Linux, Docker або GitHub Actions).

### 1. Збірка у хмарі (GitHub Actions)
Перейдіть у вкладку **Actions → Build WerkOS Overlay & Live ISO → Run workflow**.
Для офіційної збірки лишайте `build_kernel=true` — тоді workflow збере кастомне ядро Linux WerkOS і додасть його до Live ISO.

### 2. Локальна збірка на Linux / Void
```sh
# 1. За бажанням оновити версію ядра з kernel.org
./scripts/update-kernel.sh 7.3.8

# 2. Зібрати кастомні пакети WerkOS (запускати від звичайного користувача)
BUILD_KERNEL=1 ./iso/build-overlay.sh

# 3. Зібрати завантажувальний Live ISO
sudo env BUILD_KERNEL=1 ./iso/build-iso.sh
```

### 3. Встановлення з Live ISO (100% офлайн або онлайн)
Запустіть інсталятор у Live-сесії командою:
```sh
sudo werkos-install
```
Для зручного встановлення можна запустити графічний майстер **Встановлення WerkOS** зі меню застосунків. Він задає ті самі питання кроками, перевіряє вибір і передає перевірені відповіді штатному інсталятору.
За замовчуванням інсталятор встановлює систему **повністю офлайн** із Live ISO (створює LUKS2 + Btrfs і розгортає готову систему без інтернету), а за бажанням доступний онлайн-режим завантаження свіжих пакетів через XBPS.

---

## Структура проєкту

```text
WerkOS/
├── assets/branding/           # Логотип та фірмові шпалери WerkOS
├── overlay/srcpkgs/           # Шаблони пакетів xbps-src (ядро, scx-scheds, метапакети)
├── configs/                   # Конфіги sysctl, nftables, dnscrypt-proxy, PipeWire, runit, тема робочого столу
├── installer/                 # Інтерактивний інсталятор (LUKS2 + Btrfs + BIOS/UEFI)
├── iso/                       # Скрипти складання overlay-репозиторію та Live ISO (void-mklive)
├── scripts/                   # Оновлення ядра та перевірка репозиторію
├── ARCHITECTURE.md            # Детальна технічна документація
└── .github/workflows/         # Автоматична валідація та збірка ISO
```
