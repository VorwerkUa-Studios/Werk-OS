# Посібник із встановлення WerkOS

Цей посібник описує встановлення WerkOS із Live ISO на пристроях UEFI або BIOS.

## 1. Підготовка USB-диска з Ventoy

1. На наявному комп'ютері з Windows або Linux встановіть Ventoy 1.1 або новішу версію на USB-накопичувач.
2. Використовуйте USB-диск щонайменше на 8 GiB вільного місця.
3. Не розпаковуйте ISO-файл. Скопіюйте ISO безпосередньо на розділ Ventoy, наприклад:

```text
V:\werkos-universal-x86_64-YYYYMMDD.iso
```

4. Скопіюйте поруч файл `.sha256`.
5. Безпечно відключіть USB і перезавантажте цільовий комп'ютер.
6. Відкрийте boot selection у прошивці:
   - UEFI: виберіть USB у режимі UEFI.
   - BIOS/Legacy: виберіть USB у режимі BIOS/Legacy.
7. У Ventoy виберіть WerkOS ISO і натисніть **Normal Boot**.

Live ISO автоматично запускає робочий стіл як анонімний live-користувач,
тому екран входу не показується під час звичайного запуску. Після явного виходу
з сеансу знову з'являється екран входу.

Якщо ISO запущено з Ventoy, системні та kernel-журнали зберігаються в папці
`WerkOS-logs` на розділі Ventoy. Ротація обмежує їхній загальний розмір приблизно
до 1,8 GiB. Якщо розділ Ventoy недоступний для запису, журнали залишаться лише
до завершення цієї Live-сесії; система покаже відповідне повідомлення.

Не витягайте окремі файли ISO на USB і не запускайте неперевірений образ.

## 2. Перевірка ISO

Завантажте ISO і `.sha256` із same-successful GitHub Actions artifact.

Linux:

```sh
sha256sum -c werkos-universal-x86_64-YYYYMMDD.iso.sha256
```

Windows PowerShell:

```powershell
Get-FileHash .\werkos-universal-x86_64-YYYYMMDD.iso -Algorithm SHA256
```

Порівняйте результат із вмістом `.sha256`. Не встановлюйте образ із невідповідною контрольною сумою.

## 3. Перед встановленням

Підготуйте:

- резервну копію всіх важливих файлів;
- принаймні 66 GiB вільного місця для dual boot;
- підтримуваний `x86_64` процесор;
- клавіатуру, дисплей і стабільне живлення ноутбука;
- дротове або Wi-Fi з'єднання, якщо обрано онлайн-встановлення.

Повне очищення диска видаляє всі розділи й дані назавжди.
Dual boot не стискає NTFS і не видаляє Windows-розділи. Він працює тільки в уже наявному нерозподіленому просторі.

## 4. Запуск графічного інсталятора

Після завантаження Live ISO відкрийте застосунок **Встановлення WerkOS** з меню.

Графічний інсталятор запитує:

- повне очищення або dual boot;
- офлайн-встановлення з Live ISO або онлайнове оновлення XBPS;
- цільовий диск;
- ESP для dual boot;
- вільний діапазон щонайменше 66 GiB;
- hostname;
- ім'я користувача;
- часовий пояс;
- пароль шифрування диска;
- пароль користувача.

Перед руйнуванням диска GUI показує фінальне попередження і потребує підтвердження.

Командний fallback доступний через термінал:

```sh
sudo werkos-install
```

## 5. Схеми диска

UEFI-схема:

- 512 MiB FAT32 EFI System Partition;
- 1 GiB FAT32 `/boot` XBOOTLDR;
- LUKS2 Btrfs root.

BIOS-схема:

- 2 MiB BIOS Boot partition;
- 1 GiB ext4 `/boot`;
- LUKS2 Btrfs root.

Btrfs-схема:

```text
@           /
@home       /home
@games      /var/lib/games
@snapshots  /.snapshots
@var_log    /var/log
```

## 6. Перше завантаження

Після завершення встановлення:

1. Відключіть USB-диск.
2. Перезавантажте комп'ютер.
3. У firmware оберіть WerkOS на UEFI або GRUB на BIOS.
4. Розблокуйте LUKS2 passphrase.
5. Увійдіть у створеного користувача.

Відкрийте **WerkOS Control Center** для ігор, моніторингу, захисту, snapshots, RGB і оновлення. У меню програм запустіть **Програми WerkOS**, щоб знайти та встановити Firefox, Steam, Discord, Telegram, VLC, GIMP або LibreOffice. Wine (разом із Winetricks, Gecko та Mono) і Bottles закріплені як рекомендовані варіанти сумісності з Windows.

Застосунки Flathub встановлюються через Flatpak лише для поточного користувача, без прав адміністратора. Нативні XBPS-пакети використовуються для Firefox, Steam, Discord, Telegram, VLC, Xarchiver, GIMP, LibreOffice, Notepad Next і Visual Studio Code; вони працюють поза sandbox Flatpak із повними системними доступами. Wine встановлюється системно з налаштованих XBPS-репозиторіїв із запитом пароля адміністратора; Bottles і Flatseal встановлюються для поточного користувача з Flathub. У «Програмах WerkOS» є вкладки встановлення, видалення необов'язкових програм і керування дозволами Flatpak через Flatseal. Перед встановленням перевіряйте видавця пакетів. Wine не гарантує роботу всіх програм Windows: драйвери ядра, деякі DRM і багато античитів можуть не працювати. Каталог зберігається у `configs/software/apps.json`.

У вкладці **Підсвітка** є колесо системного акценту. Він змінює GTK, Waybar,
Fuzzel, Mako, Foot, Tint2, декорації Openbox/Labwc і виділення вікон.

## 7. Увімкнення Secure Boot

Тримайте Secure Boot вимкненим під час першого запуску й початкових оновлень.
До enrollment створіть резервний спосіб відновлення завантаження і перевірте процедуру
OEM для відновлення firmware keys.

Підпишіть завантажувач і UKI:

```sh
sudo sbctl create-keys
sudo sbctl sign -s /boot/efi/EFI/systemd/systemd-bootx64.efi

for uki in /boot/EFI/Linux/*.efi; do
    [ -f "$uki" ] || continue
    sudo sbctl sign -s "$uki"
done

sudo werkos-secureboot configure-dkms
sudo sbctl status
```

Перевірте що:

- systemd-boot підписаний;
- всі UKI в `/boot/EFI/Linux/` підписані;
- DKMS signing keys знаходяться в `/var/lib/sbctl/keys/db`;
- система завантажується до зміни firmware keys.

Enroll keys:

```sh
sudo sbctl enroll-keys --microsoft --firmware-builtin
```

`--microsoft` зберігає довіру до підписаних Microsoft/Windows компонентів.
`--firmware-builtin` використовує вбудовані ключі прошивки.

Після enrollment:

1. Перебудуйте наявні DKMS-модулі.
2. Тимчасово перевірте завантаження з Secure Boot вимкненим.
3. Після kernel/UKI оновлення виконайте `sudo werkos-secureboot refresh`.
4. Увімкніть Secure Boot у firmware Setup.
5. Перевірте завантаження WerkOS/systemd-boot.

Якщо Secure Boot блокує завантаження:

```sh
sbctl verify
```

Тимчасово вимкніть Secure Boot у firmware, підпишіть пропущені файли і перевірте boot повторно.
Не очищайте firmware keys без перевіреного USB-плану відновлення Windows і WerkOS.

## 8. NVIDIA і мультимедіа

WerkOS не встановлює NVIDIA Broadcast або proprietary NVIDIA packages автоматично.

Для стандартного драйвера через Void:

```sh
xbps-install -S
xbps-install -Syu nvidia
sudo reboot
```

Для системних мультимедійних залежностей:

```sh
sudo werkos-multimedia-setup
```

Ця команда не встановлює NVIDIA Broadcast і не налаштовує NVIDIA-підтримку автоматично.

## 9. Оновлення та відновлення

Під час роботи графічного сеансу WerkOS кожні 6 годин перевіряє налаштовані репозиторії Void і сповіщає про оновлення. Перевірка нічого не встановлює автоматично; встановлюйте пакети через Центр керування або команду нижче.

Оновлення та pre-update snapshot:

```sh
sudo werkos-update
```

Перед оновленням команда створює Btrfs-знімок і архів `/boot`, потім синхронізує репозиторії Void і підписаний репозиторій WerkOS. ISO лишається bootstrap і release-test образом; наступні оновлення пакетів не потребують нового ISO. Репозиторій WerkOS публікує лише підписані XBPS-пакети й заданий у `/etc/xbps.d/10-werkos.conf`. Щоденний workflow GitHub відстежує стабільні релізи `linux-werkos` і `scx-scheds` та зміни закріплених Void build-джерел. Щотижневий digest збирає оголошення kernel CVE, обговорення `sched-ext/scx` і новини Void для ручного розгляду; це сигнали, а не автоматично підтверджені вразливості, і оновлення не встановлюються.

Керування snapshot:

```sh
sudo werkos-snapshot create
sudo werkos-snapshot list
sudo werkos-snapshot prune 10
```

Offline-rollback змінює тільки system root і `/boot`, зберігаючи `/home` та `/var/lib/games`.
