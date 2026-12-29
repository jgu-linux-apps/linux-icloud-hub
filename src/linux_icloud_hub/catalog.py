"""The apps of the iCloud / Apple family that the hub knows about."""

from dataclasses import dataclass

from . import APP_ID, APP_NAME, BIN_NAME
from .i18n import _


@dataclass(frozen=True)
class AppInfo:
    key: str
    package: str          # Debian package name (also the GitHub repository name)
    name: str
    desc: str
    desktop_id: str       # .desktop file installed by the package
    icon: str             # icon name installed by the package
    fallback_icon: str    # symbolic icon when the app is not installed

    @property
    def repo(self):
        from .updates import repo_of
        return repo_of(self.package)


def apps():
    return [
        AppInfo("mail", "linux-icloud-mail", "Linux iCloud Mail", _("Mail over IMAP/SMTP, push, tray"),
                "io.github.jaro.LinuxIcloudMail.desktop", "io.github.jaro.LinuxIcloudMail", "mail-unread-symbolic"),
        AppInfo("calendar", "linux-icloud-calendar", "Linux iCloud Calendar",
                _("Calendar and Contacts (CalDAV/CardDAV)"),
                "linux-icloud-calendar.desktop", "linux-icloud-calendar", "x-office-calendar-symbolic"),
        AppInfo("photos", "linux-icloud-photos", "Linux iCloud Photos", _("Photos, map, AirPlay, Chromecast"),
                "local.linuxicloudphotos.Photos.desktop", "linux-icloud-photos", "image-x-generic-symbolic"),
        AppInfo("messages", "linux-imessage", "Linux iMessage", _("iMessage and SMS from your iPhone over Bluetooth"),
                "pl.jaro.LinuxIMessage.desktop", "pl.jaro.LinuxIMessage", "chat-message-new-symbolic"),
        AppInfo("calls", "linux-iphone-call-app", "Linux iPhone Calls", _("iPhone calls on the laptop, hands-free"),
                "linux-iphone-call-app.desktop", "linux-iphone-call-app", "call-start-symbolic"),
        AppInfo("music", "linux-apple-music-player", "Linux Apple Music Player", _("Apple Music, MusicKit + Widevine"),
                "linux-apple-music-player.desktop", "linux-apple-music-player", "folder-music-symbolic"),
        AppInfo("notes", "linux-icloud-notes", "Linux iCloud Notes", _("Write and edit your iCloud notes"),
                "io.github.jaro.LinuxIcloudNotes.desktop", "io.github.jaro.LinuxIcloudNotes",
                "accessories-text-editor-symbolic"),
        AppInfo("drive", "linux-icloud-drive", "Linux iCloud Drive", _("iCloud Drive files on Ubuntu"),
                "io.github.jaro.LinuxIcloudDrive.desktop", "io.github.jaro.LinuxIcloudDrive",
                "folder-remote-symbolic"),
    ]


def others():
    """Other apps of the JGu Linux Apps series, shown on the "Other" page."""
    return [
        AppInfo("weather", "linux-weather-near-you", "Weather Near You",
                _("Weather for your exact location: radar map, lightning, alerts"),
                "com.jgu.LinuxWeatherNearYou.desktop", "linux-weather-near-you", "weather-few-clouds-symbolic"),
        AppInfo("skytrack", "linux-skytrack", "Linux SkyTrack", _("Your flights on a map: journeys and statistics"),
                "com.jgu.LinuxSkyTrack.desktop", "linux-skytrack", "airplane-mode-symbolic"),
        AppInfo("espanol", "linux-espanol-learning", "Linux Español Learning",
                _("A real Spanish course with the live bot Paco"),
                "io.github.jgu.EspanolLearning.desktop", "linux-espanol-learning", "accessories-dictionary-symbolic"),
        AppInfo("wallpapers", "linux-aurora-wallpapers", "Linux Aurora Wallpapers",
                _("Aurora wallpapers for light and dark mode"),
                "com.jgu.LinuxAuroraWallpapers.desktop", "com.jgu.LinuxAuroraWallpapers", "preferences-desktop-wallpaper-symbolic"),
        AppInfo("screentime", "linux-screen-time-protector", "Linux Screen Time Protector",
                _("Screen time limits, window lock and a parent PIN"),
                "pl.jgu.LinuxScreenTimeProtector.desktop", "pl.jgu.LinuxScreenTimeProtector", "preferences-system-time-symbolic"),
        AppInfo("timevault", "timevault", "Linux Backup TimeVault",
                _("Full-system backups like Time Machine, with a timeline to restore"),
                "timevault.desktop", "timevault", "document-save-symbolic"),
        AppInfo("carecheck", "linux-system-care-check", "Linux System Care Check",
                _("System care: updates, safe cleanup, disk, battery, live monitor"),
                "io.github.jgu.LinuxSystemCareCheck.desktop", "io.github.jgu.LinuxSystemCareCheck", "emblem-system-symbolic"),
    ]


def all_apps():
    return apps() + others()


def hub():
    """This program itself: it updates itself from GitHub like the others."""
    return AppInfo("hub", BIN_NAME, APP_NAME, _("This program"), APP_ID + ".desktop", APP_ID,
                   "system-software-update-symbolic")


def by_key(key):
    for a in all_apps():
        if a.key == key:
            return a
    return None
