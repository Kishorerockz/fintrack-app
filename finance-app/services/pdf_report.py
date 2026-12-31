"""PDF reports. The fonts are the website's own, so notes in Tamil and Hindi can be read too."""
import os
import unicodedata

from fpdf import FPDF

FONT_FOLDER = os.path.join(os.path.dirname(__file__), 'fonts')
FONTS = ('AnekLatin', 'AnekLatinExt', 'AnekTamil', 'AnekDevanagari')  # The first is used when it has the letter
MAROON, GREY, LINE = (122, 28, 46), (110, 100, 104), (225, 215, 218)
ROW, PADDING = 6, 1.5  # Height of a line of a table and the space around it, in mm


class PdfReport(FPDF):
    def __init__(self, title, details):
        super().__init__(format='A4')
        for font in FONTS:
            self.add_font(font, '', os.path.join(FONT_FOLDER, f'{font}-Regular.ttf'))
            self.add_font(font, 'B', os.path.join(FONT_FOLDER, f'{font}-Bold.ttf'))
        self.set_fallback_fonts(FONTS[1:], exact_match=False)
        self.set_text_shaping(True)  # Joins the letters of Tamil and Hindi
        self.letters = {code for font in FONTS for code in self.fonts[font.lower()].cmap}
        self.set_title(title)
        self.set_margin(16)
        self.set_auto_page_break(True, 18)
        self.add_page()
        self.set_font(FONTS[0], 'B', 20)
        self.set_text_color(*MAROON)
        self.cell(0, 10, 'FinTrack', new_x='LMARGIN', new_y='NEXT')
        self.set_text_color(0)
        self.set_font(FONTS[0], 'B', 14)
        self.cell(0, 8, title, new_x='LMARGIN', new_y='NEXT')
        self.ln(2)
        for label, value in details:
            self.set_font(FONTS[0], '', 10)
            self.set_text_color(*GREY)
            self.cell(40, 6, label)
            self.set_text_color(0)
            self.set_font(FONTS[0], 'B', 10)
            self.multi_cell(0, 6, self.printable(value), align='L', new_x='LMARGIN', new_y='NEXT')
        self.ln(5)

    def footer(self):
        self.set_y(-13)
        self.set_font(FONTS[0], '', 8)
        self.set_text_color(*GREY)
        self.cell(0, 5, f'{self.page_no()} / {{nb}}', align='C')
        self.set_text_color(0)

    def printable(self, text):
        """Leaves out emojis, which the fonts don't have"""
        text = ''.join(c for c in str(text or '') if ord(c) in self.letters or c.isspace() or unicodedata.category(c)[0] in 'LMN')
        return ' '.join(text.split())

    def money(self, money):
        """Formats amounts, with a code such as THB when the fonts don't have the currency's symbol"""
        if not all(ord(c) in self.letters for c in money.symbol):
            money.symbol = f'{money.currency} '
        return money.format

    def paragraph(self, text):
        self.set_font(FONTS[0], '', 10)
        self.set_text_shaping(True)
        self.multi_cell(0, 6, self.printable(text), new_x='LMARGIN', new_y='NEXT')

    def rows(self, headings, rows, widths, align):
        """
        A table. Its headings are repeated on every page. Drawn cell by cell, because FPDF's own
        tables need several seconds for a thousand rows.
        """
        self._table_row(headings, widths, align, heading=True)
        for row in rows:
            lines = [self._lines(self.printable(cell), width - 2 * PADDING) for cell, width in zip(row, widths)]
            if self.will_page_break(max(map(len, lines)) * ROW + 2 * PADDING):
                self.add_page()
                self._table_row(headings, widths, align, heading=True)
            self._table_row(lines, widths, align)

    def _lines(self, text, width):
        self.set_font(FONTS[0], '', 9.5)
        self.set_text_shaping(any(ord(c) >= 0x900 for c in text))  # Slow, and English doesn't need it
        if self.get_string_width(text) + 2 * self.c_margin <= width:
            return [text]
        return self.multi_cell(width, ROW, text, align='L', dry_run=True, output='LINES')

    def _table_row(self, cells, widths, align, heading=False):
        height = (1 if heading else max(map(len, cells))) * ROW + 2 * PADDING
        left, top = self.l_margin, self.get_y()
        self.set_font(FONTS[0], 'B' if heading else '', 9.5)
        if heading:
            self.set_fill_color(*MAROON)
            self.rect(left, top, sum(widths), height, style='F')
            self.set_text_color(255)
        for cell, width, side in zip(cells, widths, align):
            for number, line in enumerate([cell] if heading else cell):
                self.set_text_shaping(any(ord(c) >= 0x900 for c in line))
                self.set_xy(left + PADDING, top + PADDING + number * ROW)
                self.cell(width - 2 * PADDING, ROW, line, align=side[0])
            left += width
        self.set_text_color(0)
        self.set_draw_color(*LINE)
        self.line(self.l_margin, top + height, left, top + height)
        self.set_xy(self.l_margin, top + height)
