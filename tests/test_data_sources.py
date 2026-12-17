import unittest

from momentum_cruncher.data_sources import extract_screener_metrics, parse_screener_html


SAMPLE_SCREENER_HTML = """
<html><body>
  <ul id="top-ratios">
    <li><span class="name">Stock P/E</span><span class="number">42.5</span></li>
    <li><span class="name">ROCE</span><span class="number">28.4</span>%</li>
    <li><span class="name">ROE</span><span class="number">22.1</span>%</li>
  </ul>
  <section id="quarters">
    <table class="data-table">
      <thead>
        <tr><th></th><th>Sep 2025</th><th>Dec 2025</th><th>Mar 2026</th><th>Jun 2026</th><th>Sep 2026</th></tr>
      </thead>
      <tbody>
        <tr><td>Sales +</td><td>1,000</td><td>1,050</td><td>1,100</td><td>1,150</td><td>1,350</td></tr>
        <tr><td>OPM %</td><td>15%</td><td>16%</td><td>16%</td><td>17%</td><td>19%</td></tr>
        <tr><td>Net Profit +</td><td>100</td><td>110</td><td>120</td><td>130</td><td>162</td></tr>
        <tr><td>EPS in Rs</td><td>10.0</td><td>11.0</td><td>12.0</td><td>13.0</td><td>16.0</td></tr>
      </tbody>
    </table>
  </section>
  <section id="profit-loss">
    <table class="data-table">
      <thead><tr><th></th><th>Mar 2024</th><th>Mar 2025</th><th>TTM</th></tr></thead>
      <tbody>
        <tr><td>Sales +</td><td>3,000</td><td>3,600</td><td>4,650</td></tr>
        <tr><td>EPS in Rs</td><td>30.0</td><td>38.0</td><td>52.0</td></tr>
      </tbody>
    </table>
  </section>
  <section id="shareholding">
    <table class="data-table">
      <thead><tr><th></th><th>Jun 2026</th><th>Sep 2026</th></tr></thead>
      <tbody>
        <tr><td>FIIs +</td><td>14.20%</td><td>15.45%</td></tr>
        <tr><td>DIIs +</td><td>18.10%</td><td>18.60%</td></tr>
      </tbody>
    </table>
  </section>
</body></html>
"""


class TestScreenerParser(unittest.TestCase):
    def test_parse_and_extract_metrics(self):
        ratios, tables = parse_screener_html(SAMPLE_SCREENER_HTML)
        metrics = extract_screener_metrics("TESTCO", ratios, tables)

        self.assertEqual(metrics["latest_q"], "Sep 2026")
        self.assertEqual(metrics["roce"], 28.4)
        self.assertEqual(metrics["roe"], 22.1)
        self.assertEqual(metrics["pe"], 42.5)
        self.assertEqual(metrics["q0_sales_yoy"], 35.0)
        self.assertEqual(metrics["q0_eps_yoy"], 60.0)
        self.assertEqual(metrics["q0_opm_chg_bps"], 400.0)
        self.assertEqual(metrics["q0_npm_chg_bps"], 200.0)
        self.assertEqual(metrics["fy_sales_yoy"], 20.0)
        self.assertEqual(metrics["fy_eps_yoy"], 26.7)
        self.assertEqual(metrics["fii_chg"], 1.25)
        self.assertEqual(metrics["dii_chg"], 0.5)


if __name__ == "__main__":
    unittest.main()
