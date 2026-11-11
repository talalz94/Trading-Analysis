# indie:lang_version = 5
# LINE REACH PROBE -- paste on the chart where a line went missing (BTC 1m), take a screenshot.
#
# Trendlines MTF draws a line from at most 250 candles back, because on 11 Nov 2026 the one line
# Exness did not draw started ~1,700 candles back and every line it did draw started within
# ~270. That keeps a long 15m line short on a 1m chart. This finds the real limit, so long lines
# can be drawn whole.
#
# Put it on an OPEN market (BTC): it draws on the live candle's ticks. Remove it after the
# screenshot. On the live candle it draws one row per distance (100 ... 2,500 candles back, and the first
# candle on the chart), each row three ways:
#   GREEN  a line FROM that far back TO 10 candles ahead (how Trendlines MTF draws)
#   BLUE   the same line drawn the other way round, from ahead back to there (just below it)
#   a tag at the far end ("1000") and one at the near end ("1000 back")
# A row that shows in full = Exness draws from that far back. Where the rows stop showing is the
# limit. If the blue rows reach further than the green ones, drawing lines backwards is the fix.
#
# Second run: open the settings, tick "Read 3,000 candles back while loading", and screenshot
# again. If more rows show, the limit is how far back the indicator READS, and Trendlines MTF can
# read further. If the indicator then fails to load, copy the error message back.
from math import nan
from indie import indicator, param, color, line_style, MainContext
from indie.color import rgba
from indie.drawings import LineSegment, LabelAbs, AbsolutePosition


@indicator('Line reach probe', overlay_main_pane=True)
@param.bool('deep', default=False, title='Read 3,000 candles back while loading')
class Main(MainContext):
    def __init__(self, deep):
        self._deep = deep
        self._secs = float(self.time_frame.to_minutes()) * 60.0
        self._backs = [100, 200, 300, 400, 500, 750, 1000, 1500, 2500, -1]   # -1 = first candle
        t0: list[float] = []
        h0: list[float] = []
        l0: list[float] = []
        self._times = self.new_var(t0)             # closed candles' open times (own memory:
        self._highs = self.new_var(h0)             # a live read deeper than any while loading
        self._lows = self.new_var(l0)              # fails on Exness)
        self._seen = self.new_var(nan)

    def calc(self):
        if self._deep:
            self._seen.set(self.time[3000])          # makes the series keep 3,000 candles
        if self.is_closed_bar:
            self._times.get().append(self.time[0])
            self._highs.get().append(self.high[0])
            self._lows.get().append(self.low[0])
            if len(self._times.get()) > 3000:
                self._times.get().pop(0)
                self._highs.get().pop(0)
                self._lows.get().pop(0)
        if self.is_closed_bar or not self.is_last_bar:
            return                                   # drawn on each tick of the live candle;
                                                     # Exness clears a tick's drawings at the next
        times = self._times.get()
        n = len(times)
        if n < 2:
            return
        lo = self.low[0]
        hi = self.high[0]
        q = max(0, n - 300)
        while q < n:                                 # the price range of the last 300 candles
            lo = min(lo, self._lows.get()[q])
            hi = max(hi, self._highs.get()[q])
            q += 1
        step = (hi - lo) / 12.0
        now = self.time[0]
        ahead = now + 10.0 * self._secs
        for r in range(len(self._backs)):
            k = self._backs[r]
            i = n - 1 - k
            word = str(k)
            if k < 0:
                i = 0
                word = 'first'
            if i >= 0:
                t = times[i]
                y = lo + step * float(r + 1)
                g = LineSegment(AbsolutePosition(t, y), AbsolutePosition(ahead, y),
                                color=color.GREEN, line_style=line_style.SOLID, line_width=2)
                b = LineSegment(AbsolutePosition(ahead, y - step * 0.3),
                                AbsolutePosition(t, y - step * 0.3),
                                color=color.BLUE, line_style=line_style.SOLID, line_width=2)
                far = LabelAbs(word, AbsolutePosition(t, y), bg_color=rgba(0, 0, 0, 0.6),
                               text_color=rgba(255, 255, 255, 1.0), font_size=10)
                near = LabelAbs(word + ' back', AbsolutePosition(ahead, y),
                                bg_color=rgba(0, 0, 0, 0.6), text_color=rgba(255, 255, 255, 1.0),
                                font_size=10)
                self.chart.draw(g)
                self.chart.draw(b)
                self.chart.draw(far)
                self.chart.draw(near)
