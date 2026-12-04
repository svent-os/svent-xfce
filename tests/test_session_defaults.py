import importlib.util
import os
import re
import sys
import tempfile
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'panel/scripts'))


def load_script(path, name):
    loader = SourceFileLoader(name, str(ROOT / path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


theme = load_script('panel/generate-theme.py', 'svent_theme')
netwatch = load_script('panel/netwatch.py', 'svent_netwatch')
terminal = load_script('bin/svent-xfce-terminal', 'svent_terminal')
tool_terminal = load_script('bin/svent-xfce-tool-terminal', 'svent_tool_terminal')
screenshot = load_script('bin/svent-xfce-screenshot', 'svent_screenshot')


def read_xpm(path):
    lines = path.read_text().splitlines()
    width, height, count, size = map(int, re.search(r'"(\d+) (\d+) (\d+) (\d+)"', lines[2]).groups())
    palette = {}
    for line in lines[3:3 + count]:
        match = re.match(r'"(.{%d}) c #([0-9a-f]{6})"' % size, line)
        palette[match[1]] = tuple(int(match[2][index:index + 2], 16) for index in (0, 2, 4))
    rows = []
    for line in lines[3 + count:3 + count + height]:
        text = line.strip().rstrip(',').strip('"')
        rows.append([palette[text[index:index + size]] for index in range(0, width * size, size)])
    return width, height, rows


class WindowThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.output = Path(cls.folder.name)
        theme.generate(cls.output)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_all_frame_and_button_images_exist(self):
        names = ['title-%d-%s' % (index, state) for index in range(1, 6) for state in ('active', 'inactive')]
        names += [part + '-' + state for part in ('left', 'right', 'bottom', 'bottom-left', 'bottom-right', 'top-left', 'top-right') for state in ('active', 'inactive')]
        names += [button + '-' + state for button in ('close', 'hide', 'maximize', 'maximize-toggled', 'shade', 'shade-toggled', 'stick', 'stick-toggled', 'menu') for state in theme.STATES]
        for name in names:
            self.assertTrue((self.output / (name + '.xpm')).is_file(), name)
        self.assertTrue((self.output / 'themerc').is_file())

    def test_title_images_share_one_height(self):
        heights = {read_xpm(self.output / ('title-%d-active.xpm' % index))[1] for index in range(1, 6)}
        self.assertEqual(heights, {theme.HEIGHT})

    def test_traffic_light_colors(self):
        center = theme.BUTTON // 2
        close = read_xpm(self.output / 'close-active.xpm')[2][center][center]
        hide = read_xpm(self.output / 'hide-active.xpm')[2][center][center]
        maximize = read_xpm(self.output / 'maximize-active.xpm')[2][center][center]
        self.assertTrue(close[0] > 200 and close[1] < 130 and close[2] < 130)
        self.assertTrue(hide[0] > 200 and hide[1] > 150 and hide[2] < 100)
        self.assertTrue(maximize[0] > 150 and maximize[2] > 180 and maximize[1] < maximize[0])

    def test_glyph_only_appears_on_hover(self):
        center = theme.BUTTON // 2
        idle = read_xpm(self.output / 'close-active.xpm')[2]
        hover = read_xpm(self.output / 'close-prelight.xpm')[2]
        self.assertNotEqual(idle, hover)
        self.assertEqual(len({tuple(row[center]) for row in idle[center - 2:center + 3]}), 1)
        self.assertGreater(len({tuple(row[center]) for row in hover[center - 2:center + 3]}), 1)

    def test_inactive_buttons_are_gray(self):
        center = theme.BUTTON // 2
        for button in ('close', 'hide', 'maximize'):
            red, green, blue = read_xpm(self.output / (button + '-inactive.xpm'))[2][center][center]
            self.assertLess(max(red, green, blue) - min(red, green, blue), 30)

    def test_title_images_have_no_vertical_lines_to_tile(self):
        for state in ('active', 'inactive'):
            for index in range(1, 6):
                width, height, rows = read_xpm(self.output / ('title-%d-%s.xpm' % (index, state)))
                for row in rows:
                    self.assertEqual(len(set(row)), 1, (index, state))

    def test_buttons_blend_with_the_title_bar(self):
        for state, title in (('active', theme.ACTIVE_TITLE), ('inactive', theme.INACTIVE_TITLE)):
            for button in ('close', 'hide', 'maximize', 'menu'):
                rows = read_xpm(self.output / ('%s-%s.xpm' % (button, state)))[2]
                self.assertEqual(rows[0][0], title)
                self.assertEqual(rows[-1][-1], title)
        _, _, line = read_xpm(self.output / 'title-2-active.xpm')
        self.assertEqual(line[1][0], theme.ACTIVE_TITLE)
        self.assertGreater(sum(theme.ACTIVE_LINE), sum(theme.ACTIVE_TITLE) + 150)

    def test_session_uses_the_theme(self):
        text = (ROOT / 'skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml').read_text()
        self.assertIn('name="theme" type="string" value="SventOS"', text)


class TerminalTests(unittest.TestCase):
    def test_title_and_class(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'XDG_CONFIG_HOME': folder}), patch('os.access', return_value=False):
            arguments = terminal.kitty_arguments()
        self.assertEqual(arguments[0], 'kitty')
        self.assertEqual(arguments[arguments.index('--title') + 1], 'SventOS Terminal')
        self.assertEqual(arguments.count('--config'), 1)

    def test_personal_configuration_is_applied_last(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'XDG_CONFIG_HOME': folder}), patch('os.access', return_value=False):
            (Path(folder) / 'svent').mkdir()
            (Path(folder) / 'svent/kitty.conf').write_text('font_size 13\n')
            arguments = terminal.kitty_arguments()
        self.assertEqual(arguments.count('--config'), 2)
        self.assertTrue(arguments[-1].endswith('svent/kitty.conf'))

    def test_tool_terminal_keeps_its_own_title(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'XDG_CONFIG_HOME': folder}):
            arguments = tool_terminal.kitty_arguments('SventOS Tools')
        self.assertEqual(arguments[arguments.index('--title') + 1], 'SventOS Tools')

    def test_kitty_configuration_is_valid_and_titled_by_launcher(self):
        text = (ROOT / 'share/xfce-terminal/kitty.conf').read_text()
        self.assertIn('hide_window_decorations no', text)
        self.assertIn('term xterm-256color', text)
        self.assertIn('cursor_shape block', text)
        self.assertNotIn('cursor_shape beam', text)
        self.assertIn('placement_strategy top-left', text)
        self.assertIn('resize_debounce_time 0 0', text)
        self.assertIn('tab_bar_background none', text)
        self.assertIn('tab_bar_margin_color none', text)
        self.assertIn('shell_integration enabled no-cursor', text)
        padding = re.search(r'^window_padding_width (\d+)(?: (\d+))?(?: (\d+))?(?: (\d+))?$', text, re.M)
        self.assertLessEqual(max(int(value) for value in padding.groups() if value), 8)
        for line in text.splitlines():
            self.assertFalse(line.lstrip().startswith('#'))

    def test_modern_kitty_gets_the_attached_scrollbar(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {'XDG_CONFIG_HOME': folder}):
            with patch('os.access', return_value=True):
                arguments = terminal.kitty_arguments()
                tool_arguments = tool_terminal.kitty_arguments('SventOS Tools')
        self.assertEqual(arguments[0], terminal.MODERN_KITTY)
        self.assertIn(terminal.SCROLLBAR_CONFIG, arguments)
        self.assertEqual(tool_arguments[0], tool_terminal.MODERN_KITTY)
        self.assertIn(tool_terminal.SCROLLBAR_CONFIG, tool_arguments)
        text = (ROOT / 'share/xfce-terminal/kitty-scrollbar.conf').read_text()
        self.assertIn('scrollbar_gap 0.0', text)
        self.assertIn('scrollbar_handle_color #5b6670', text)
        self.assertIn('scrollbar_width 0.8', text)
        self.assertIn('scrollbar_hover_width 0.8', text)
        self.assertIn('scrollbar_hitbox_expansion 0.0', text)
        for line in text.splitlines():
            self.assertFalse(line.lstrip().startswith('#'))

    def test_modern_kitty_is_installed_by_the_package(self):
        script = (ROOT / 'bin/svent-xfce-kitty-setup').read_text()
        self.assertIn('/opt/svent-kitty-0.43.1', script)
        self.assertIn('installer=version-0.43.1', script)
        self.assertIn('svent-xfce-kitty-setup', (ROOT / 'debian/svent-xfce.postinst').read_text())
        self.assertIn('bin/svent-xfce-kitty-setup usr/bin/', (ROOT / 'debian/install').read_text())
        self.assertIn('curl', (ROOT / 'debian/control').read_text())
        self.assertIn('scrollbar always', (ROOT / 'share/xfce-terminal/kitty-scrollbar.conf').read_text())
        self.assertEqual(terminal.MODERN_KITTY, '/opt/svent-kitty-0.43.1/kitty.app/bin/kitty')

    def test_long_outputs_stay_in_the_scrollback(self):
        text = (ROOT / 'share/xfce-terminal/kitty.conf').read_text()
        lines = int(re.search(r'^scrollback_lines (\d+)$', text, re.M).group(1))
        pager = int(re.search(r'^scrollback_pager_history_size (\d+)$', text, re.M).group(1))
        self.assertGreaterEqual(lines, 100000)
        self.assertGreaterEqual(pager, 256)

    def test_scrollbar_hugs_the_right_edge(self):
        text = (ROOT / 'share/xfce-terminal/kitty.conf').read_text()
        self.assertIn('window_padding_width 5 0 5 8', text)

    def test_tool_terminal_drops_launcher_flags(self):
        self.assertEqual(tool_terminal.tool_command(['-e', 'svent-run', 'nmap', '-h']), ['nmap', '-h'])
        self.assertEqual(tool_terminal.tool_command(['-x', 'nmap']), ['nmap'])
        self.assertEqual(tool_terminal.tool_command(['svent-run', 'nmap']), ['nmap'])
        self.assertEqual(tool_terminal.tool_command(['--', 'nmap -h']), ['nmap', '-h'])
        self.assertEqual(tool_terminal.tool_command([]), [])

    def test_glib_terminal_launcher_uses_the_tool_terminal(self):
        text = (ROOT / 'bin/xdg-terminal-exec').read_text()
        self.assertIn('exec /usr/bin/svent-xfce-tool-terminal "$@"', text)
        self.assertIn('bin/xdg-terminal-exec usr/bin/', (ROOT / 'debian/install').read_text())
        self.assertIn('share/xfce-terminal/kitty-scrollbar.conf usr/share/svent/xfce-terminal/', (ROOT / 'debian/install').read_text())

    def test_launchers_use_the_wrapper(self):
        for path in ('skel/.config/xfce4/panel/launcher-904/terminal.desktop', 'share/applications/svent-terminal.desktop', 'share/xfce4/helpers/svent-xfce-terminal.desktop'):
            self.assertIn('svent-xfce-terminal', (ROOT / path).read_text())
        shortcuts = (ROOT / 'skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml').read_text()
        self.assertNotIn('value="xfce4-terminal"', shortcuts)


class MenuTests(unittest.TestCase):
    def test_profile_button_no_longer_launches_mugshot(self):
        text = (ROOT / 'skel/.config/xfce4/panel/whiskermenu-901.rc').read_text()
        self.assertIn('show-command-profile=false', text)
        self.assertNotIn('mugshot', text)
        self.assertIn('svent-terminal.desktop', text)

    def test_vpn_icon_is_a_white_padlock_without_a_shield(self):
        text = (ROOT / 'panel/icons/vpn.svg').read_text()
        self.assertIn('<rect', text)
        self.assertIn('#FFFFFF', text)
        self.assertNotIn('M12 2l8 4', text)
        self.assertNotIn('#A3BE8C', text)

    def test_highlight_is_red_without_a_side_bar(self):
        for path in ('skel/.config/xfce4/panel/svent-panel.css', 'panel/panel.css'):
            text = (ROOT / path).read_text()
            rule = re.search(r'menu menuitem:hover, menu menuitem:selected \{([^}]*)\}', text).group(1)
            self.assertIn('background-color: #873c3b', rule)
            self.assertIn('border-image: none', rule)
            self.assertNotIn('inset', text)
            self.assertNotIn('#3a4651; color', text)
        self.assertEqual((ROOT / 'skel/.config/xfce4/panel/svent-panel.css').read_text(), (ROOT / 'panel/panel.css').read_text())


class ScreenshotTests(unittest.TestCase):
    def test_flameshot_modes(self):
        self.assertEqual(screenshot.flameshot_command('fullscreen'), ['flameshot', 'full', '--raw'])
        self.assertEqual(screenshot.flameshot_command('region'), ['flameshot', 'gui', '--raw'])

    def test_shortcuts_follow_requested_keys(self):
        text = (ROOT / 'skel/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml').read_text()
        self.assertIn('name="&lt;Super&gt;s" type="string" value="svent-xfce-screenshot fullscreen"', text)
        self.assertIn('name="&lt;Super&gt;&lt;Shift&gt;s" type="string" value="svent-xfce-screenshot region"', text)


def device(name, addresses=(), flags=('BROADCAST', 'MULTICAST', 'UP', 'LOWER_UP'), state='UP', kind='ether'):
    return {'ifname': name, 'flags': list(flags), 'operstate': state, 'link_type': kind,
            'addr_info': [{'family': family, 'local': local, 'scope': scope} for family, local, scope in addresses]}


class NetworkWatchTests(unittest.TestCase):
    def test_wired_link_without_address_is_stalled(self):
        self.assertEqual(netwatch.stalled([device('ens33')]), ['ens33'])

    def test_wired_link_with_address_is_healthy(self):
        self.assertEqual(netwatch.stalled([device('ens33', [('inet', '192.168.1.20', 'global')])]), [])

    def test_link_local_only_is_stalled(self):
        self.assertEqual(netwatch.stalled([device('ens33', [('inet', '169.254.3.4', 'link'), ('inet6', 'fe80::1', 'link')])]), ['ens33'])

    def test_ipv6_only_network_is_healthy(self):
        self.assertEqual(netwatch.stalled([device('ens33', [('inet6', '2001:db8::5', 'global')])]), [])

    def test_unplugged_loopback_and_virtual_devices_are_ignored(self):
        devices = [device('ens33', flags=('BROADCAST', 'MULTICAST'), state='DOWN'), device('lo', kind='loopback'),
                   device('docker0', kind='ether'), device('veth12ab', kind='ether'), device('tun0', kind='none')]
        self.assertEqual(netwatch.stalled(devices), [])

    def test_states_are_parsed_and_connecting_is_not_interrupted(self):
        states = netwatch.parse_states('ens33:connecting (getting IP configuration)\nlo:unmanaged\n')
        self.assertFalse(netwatch.should_recover(states['ens33']))
        self.assertTrue(netwatch.should_recover(states['lo']))
        self.assertTrue(netwatch.should_recover('disconnected'))


if __name__ == '__main__':
    unittest.main()
