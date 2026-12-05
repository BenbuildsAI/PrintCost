#!/usr/bin/env python3
"""PrintCost: a mouse-friendly terminal calculator."""
from decimal import Decimal, InvalidOperation
import os
import re
import select
import sys
import threading
from textual.app import App, ComposeResult
from textual.containers import VerticalScroll
from textual.widgets import Header, Footer, Input, Label, Select, Static, Collapsible, Button

# Families/variants researched from Prusa, Bambu Lab, and 3DXTECH guides.
MATERIALS = [
    'PLA', 'PLA+ / tough PLA', 'PLA silk', 'PLA matte', 'PLA high-flow',
    'PLA wood-filled', 'PLA metal-filled', 'PLA glow-in-the-dark', 'PLA-CF',
    'PETG', 'PETG high-flow', 'PETG-CF', 'PETG-GF', 'PET', 'PET-CF', 'CPE / copolyester',
    'ABS', 'ABS-GF', 'ABS-CF', 'ASA', 'ASA-CF',
    'TPU (flexible)', 'TPU 95A', 'TPU high-flow', 'TPE (flexible)',
    'PA / Nylon', 'PA6', 'PA12', 'PA6-CF', 'PA6-GF', 'PA12-CF', 'PAHT-CF', 'PPA', 'PPA-CF',
    'PC / Polycarbonate', 'PC blend', 'PC-CF', 'PP / Polypropylene', 'PP-CF', 'PP-GF',
    'PVB', 'PVA (soluble support)', 'BVOH (soluble support)', 'HIPS',
    'PPS', 'PPS-CF', 'PEI / ULTEM 1010', 'PEI / ULTEM 9085', 'PEEK', 'PEEK-CF',
    'PEEK-GF', 'PEKK', 'PEKK-CF', 'PPSU', 'PSU', 'PVDF',
    'ESD / conductive blend', 'Flame-retardant blend', 'Custom / other',
]


def number(text, label, positive=False):
    try:
        n = Decimal(text.strip())
    except InvalidOperation:
        raise ValueError(f'Enter {label}.') from None
    if not n.is_finite() or n < 0 or n > Decimal('1000000000'):
        raise ValueError(f'{label.capitalize()} must be a finite, nonnegative number below 1 billion.')
    if positive and n == 0:
        raise ValueError(f'{label.capitalize()} must be greater than zero.')
    return n


def parse_time(text):
    text = text.strip().lower()
    if ':' in text:
        match = re.fullmatch(r'(\d+):(\d{1,2})', text)
        if not match or int(match[2]) >= 60:
            raise ValueError('Use H:MM with minutes from 00 to 59.')
        hours = number(match[1], 'hours') + Decimal(match[2]) / 60
    elif re.fullmatch(r'\d+(?:\.\d+)?', text):
        hours = number(text, 'hours')
    else:
        match = re.fullmatch(r'(?:(\d+(?:\.\d+)?)\s*h(?:ours?|rs?)?)?\s*(?:(\d+(?:\.\d+)?)\s*m(?:in(?:ute)?s?)?)?', text)
        if not match or not any(match.groups()):
            raise ValueError('Enter time like 2h 30m, 2:30, 150m, or 2.5 (hours).')
        hours = number(match[1] or '0', 'hours') + number(match[2] or '0', 'minutes') / 60
    if hours <= 0:
        raise ValueError('Print time must be greater than zero.')
    return hours


def calculate(time, grams, price, watts, rate, machine, waste):
    hours = parse_time(time)
    grams, price, watts, rate, machine, waste = [
        number(value, label)
        for value, label in zip((grams, price, watts, rate, machine, waste),
                               ('filament grams', 'price per kilogram', 'printer watts',
                                'electricity rate', 'machine cost', 'extra waste'))]
    material = grams * (1 + waste / 100) * price / 1000
    power = hours * watts / 1000 * rate
    wear = hours * machine
    return material, power, wear, material + power + wear


class CostInput(Input):
    BINDINGS = [('ctrl+a', 'select_all', 'Select all')]

    def action_select_all(self):
        self.action_home()
        self.action_end(True)


class PrintCost(App):
    TITLE = 'PrintCost'
    SUB_TITLE = 'Your print, priced clearly'
    BINDINGS = [('ctrl+q', 'quit', 'Quit'), ('ctrl+r', 'reset', 'Reset')]
    CSS = '''
    Screen { background: #0c1422; }
    Header { background: #15263c; color: #80e5d4; }
    #body { padding: 1 3; }
    #intro { color: #80e5d4; text-style: bold; margin-bottom: 1; }
    Label { margin-top: 1; color: #c8d7e8; }
    Input, Select { width: 100%; max-width: 90; }
    SelectOverlay { max-height: 14; }
    #hint, #price_hint { color: #a2b5ca; height: auto; }
    #result { margin-top: 1; padding: 1 2; border: round #58d9bd; height: auto; min-height: 7; }
    Collapsible { margin-top: 1; }
    #calculate { margin-top: 1; width: 100%; max-width: 90; }
    Footer { background: #15263c; }
    '''
    ids = ('time', 'grams', 'price', 'watts', 'rate', 'machine', 'waste')
    defaults = ('2h 30m', '100', '', '120', '0.15', '0', '0')

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id='body'):
            yield Static('PRINT DETAILS  /  Click a field and type', id='intro')
            yield Label('Print time')
            yield CostInput('2h 30m', placeholder='2h 30m, 2:30, 150m, or 2.5 hours', id='time')
            yield Label('Filament type — click to open, scroll, then click to select')
            yield Select([(name, name) for name in MATERIALS], value='PLA', allow_blank=False, id='filament')
            yield Label('Filament used (grams, including supports and purge)')
            yield CostInput('100', id='grams')
            yield Label('Filament price ($ per kg)')
            yield CostInput(placeholder='Price for 1 kg, e.g. 24.99', id='price')
            yield Static('Prices vary by brand and spool. Changing filament clears the price.', id='price_hint')
            with Collapsible(title='Electricity, machine time & extra waste', collapsed=True):
                for label, name, value in [('Average printer power (watts)', 'watts', '120'),
                                           ('Electricity price ($ / kWh)', 'rate', '0.15'),
                                           ('Machine cost ($ / hour, optional)', 'machine', '0'),
                                           ('Extra waste (%, optional)', 'waste', '0')]:
                    yield Label(label)
                    yield CostInput(value, id=name)
                yield Static('120 W and $0.15/kWh are editable example assumptions. No labor or profit is added.', id='hint')
            yield Button('Calculate', id='calculate', variant='success')
            yield Static('Enter your details, then press Calculate.', id='result')
        yield Footer()

    def on_mount(self):
        self.invalidate_estimate()

    def on_input_changed(self, event: Input.Changed):
        self.invalidate_estimate()

    def on_select_changed(self, event: Select.Changed):
        if event.select.id == 'filament' and self.is_mounted:
            self.query_one('#price', Input).value = ''
            self.invalidate_estimate()

    def invalidate_estimate(self):
        self.receipt = 'Not calculated. Press Calculate to get the current price.'
        if self.query('#result'):
            self.query_one('#result', Static).update(self.receipt)

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == 'calculate':
            self.refresh_estimate()
            self.query_one('#result').scroll_visible()

    def refresh_estimate(self):
        if not all(self.query('#' + name) for name in self.ids):
            return
        result = self.query_one('#result', Static)
        try:
            costs = calculate(*(self.query_one('#' + name, Input).value for name in self.ids))
            material = self.query_one('#filament', Select).value
            text = (f'{material}  |  ESTIMATED COST\n\n'
                    f'Filament       ${costs[0]:,.2f}\nElectricity    ${costs[1]:,.2f}\n'
                    f'Machine time   ${costs[2]:,.2f}\n\nTOTAL          ${costs[3]:,.2f}')
            self.receipt = text
        except ValueError as exc:
            text = str(exc)
            self.receipt = 'Estimate incomplete: ' + text
        result.update(text)

    def action_reset(self):
        self.query_one('#filament', Select).value = 'PLA'
        for name, value in zip(self.ids, self.defaults):
            self.query_one('#' + name, Input).value = value
        self.query_one('#time', Input).focus()


def main():
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        print('Open an interactive Terminal and type filament.')
        return 1
    # Detect closing the terminal, including when SIGHUP is not delivered.
    stopped = threading.Event()
    poller = select.poll()
    disconnected = select.POLLHUP | select.POLLERR | select.POLLNVAL
    poller.register(sys.stdin.fileno(), disconnected)
    def watch():
        while not stopped.is_set():
            if any(flags & disconnected for _, flags in poller.poll(250)):
                os._exit(0)
    worker = threading.Thread(target=watch, daemon=True)
    worker.start()
    app = PrintCost()
    try:
        app.run()
    finally:
        stopped.set()
        worker.join(timeout=1)
    print('\nPRINTCOST\n' + getattr(app, 'receipt', 'No estimate entered.'))
    print('\nType filament to estimate another print.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
