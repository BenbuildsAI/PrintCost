import asyncio
from decimal import Decimal
import unittest
from print_cost import parse_time, calculate, PrintCost, MATERIALS
from textual.widgets import Input, Select, Static
from textual import events

class Calculations(unittest.TestCase):
    def test_time_formats(self):
        for text in ('2h 30m', '2:30', '150m', '2.5', '2 hours 30 minutes'):
            self.assertEqual(parse_time(text), Decimal('2.5'))
        self.assertEqual(parse_time('1h'), 1)
        for text in ('', 'NaN', '-2', '2:60', '0', '2hours nonsense'):
            with self.assertRaises(ValueError): parse_time(text)

    def test_costs(self):
        self.assertEqual(calculate('2:30','100','20','120','.15','0','0')[-1], Decimal('2.045'))
        self.assertEqual(calculate('2:30','100','40','120','.15','1','10')[-1], Decimal('6.945'))
        for bad in ('NaN','Infinity','-1',''):
            with self.assertRaises(ValueError): calculate('2h',bad,'20','120','.15','0','0')

class Interface(unittest.IsolatedAsyncioTestCase):
    async def test_mouse_select_and_typed_time(self):
        app = PrintCost()
        async with app.run_test(size=(100, 45)) as pilot:
            await pilot.pause()
            await pilot.click('#time')
            await pilot.press('ctrl+a', '1', 'h', ' ', '3', '0', 'm')
            await pilot.click('#price')
            await pilot.press('2', '0')
            await pilot.pause()
            self.assertIn('Not calculated', app.receipt)
            self.assertFalse(app.query('#spool'))
            await pilot.click('#calculate')
            await pilot.pause()
            self.assertIn('TOTAL          $2.03', app.receipt)
            app.query_one('#grams', Input).value = '200'
            await pilot.pause()
            self.assertIn('Not calculated', app.receipt)
            await pilot.click('#calculate')
            await pilot.pause()
            self.assertIn('TOTAL          $4.03', app.receipt)
            app.query_one('#time', Input).value = 'nonsense'
            await pilot.pause()
            await pilot.click('#calculate')
            await pilot.pause()
            self.assertIn('Estimate incomplete', app.receipt)
            await pilot.click('#filament')
            await pilot.pause()
            select = app.query_one('#filament', Select)
            self.assertTrue(select.expanded)
            overlay = app.query_one('SelectOverlay')
            # A real mouse click on a different visible dropdown row.
            await pilot.click(overlay, offset=(4, 3))
            await pilot.pause()
            self.assertFalse(select.expanded)
            self.assertNotEqual(select.value, 'PLA')
            self.assertEqual(app.query_one('#price', Input).value, '')
            await pilot.click('#filament')
            overlay = app.query_one('SelectOverlay')
            for _ in range(6):
                overlay.post_message(events.MouseScrollDown(overlay, 3, 3, 0, 1, 0, False, False, False))
                await pilot.pause()
            self.assertGreater(overlay.scroll_y, 0)
            await pilot.press('end', 'enter')
            await pilot.pause()
            self.assertEqual(select.value, MATERIALS[-1])
            app.save_screenshot('/private/tmp/PrintCost-update/preview.svg')

if __name__ == '__main__': unittest.main()
