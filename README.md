# Svent XFCE

Version 0.6.4 uses an independent XFCE layout with a full-width dark top panel,
searchable Whisker Applications menu, Firefox ESR, file manager, SventOS
Terminal, three miniature workspaces, IP, tray, audio, power and a HH:MM clock.
Super and Super+D open the searchable menu. Desktop icons are disabled.

`panel/profile.json` is the panel source. `panel/generate.py` generates its XML
at build time. No autostart rebuilds or restarts the panel.
`panel/apply.py` explicitly reloads panel properties; `--restore` restores its
previous properties. It does not change wallpaper or terminal settings.

IP polling uses milliseconds: 2000 means two seconds. Interface priority is
unchanged. Clicking the icon or address copies the current selected IP.
SVENT_INTERFACE optionally fixes an interface. Individual ip commands time out.
VPN interfaces use a white padlock icon.

`panel/netwatch.py` runs in the session and watches wired and wireless links.
When a link has carrier but no usable address for about nine seconds and
NetworkManager is not already configuring it, it asks NetworkManager to connect
the device again, at most once every thirty seconds. The package also sets
`[ifupdown] managed=true` so NetworkManager manages interfaces that the
installer left in /etc/network/interfaces.

Wallpapers stay in `/usr/share/backgrounds/svent/`, supplied by svent-artwork.
The XFCE xinitrc prepares monitor properties before starting the desktop and
preserves readable custom backgrounds. It removes the old wallpaper wait loop.
Desktop Backgrounds opens native settings; choose the landscape or portrait
folder there. The explicit `svent-xfce-wallpaper` command calls core's selector.

The terminal is kitty started by `svent-xfce-terminal` with
`/usr/share/svent/xfce-terminal/kitty.conf` and the fixed title
"SventOS Terminal". Put overrides in `~/.config/svent/kitty.conf`; it is
loaded after the system file. Catalog tools open through
`svent-xfce-tool-terminal`, which uses the same kitty configuration. The Xfce
Terminal menu entry is hidden for users but the program stays installed.

`panel/generate-theme.py` draws the SventOS xfwm4 theme at build time into
`share/themes/SventOS/xfwm4`. Window buttons are circles: yellow minimize,
purple maximize and red close. A symbol appears on hover. Edit the colors and
sizes at the top of the script and rebuild.

Screenshots use Flameshot through `svent-xfce-screenshot`. Super+S captures the
full screen and Super+Shift+S selects a region. Print, Shift+Print and Alt+Print
behave the same way, with Alt+Print capturing a window through
xfce4-screenshooter. Each capture is saved in `~/Pictures/Clipboard`, copied to
the clipboard and announced with a notification.

Build on Linux with `dpkg-buildpackage -b -us -uc`. Install with XFCE logged out
so xfconfd cannot overwrite deployed XML. New settings take effect next login.
Validate rendering, wallpaper startup and pointer behavior in the target VM.
