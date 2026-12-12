"""Non-visual control state. No Tk widgets or hidden classic screen."""

class ControlState:
    def __init__(self, **options):
        self.options = dict(options)

    def config(self, **options):
        self.options.update(options)

    configure = config

    def cget(self, key):
        return self.options.get(key, '')


class ValueControl:
    def __init__(self, low, high, value, resolution=1, command=None):
        self.low, self.high = low, high
        self.resolution = resolution
        self.command = command
        self.value = self._normalize(value)

    def _normalize(self, value):
        value = float(value)
        if self.resolution:
            value = round(round(value / self.resolution) * self.resolution, 8)
        value = max(min(self.low, self.high), min(max(self.low, self.high), value))
        return int(value) if self.resolution == 1 else value

    def get(self):
        return self.value

    def set(self, value):
        old = self.value
        self.value = self._normalize(value)
        if self.command is not None and old != self.value:
            self.command(str(self.value))

    def cget(self, key):
        return {'from': self.low, 'to': self.high, 'resolution': self.resolution}[key]


class TextState:
    def __init__(self, value=''):
        self.value = value
    def get(self): return self.value
    def set(self, value): self.value = str(value)


class ListState:
    def __init__(self):
        self.items = []
        self.selected = ()
    def delete(self, start, end=None):
        if start == 0 and end == 'end':
            self.items.clear(); self.selected = ()
        else:
            del self.items[int(start):int(start)+1]
    def insert(self, index, value):
        if index == 'end': self.items.append(value)
        else: self.items.insert(int(index), value)
    def curselection(self): return self.selected
    def see(self, index): pass  # The skin handles its own scrolling.
