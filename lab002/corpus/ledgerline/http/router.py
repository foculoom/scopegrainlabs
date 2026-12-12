"""Minimal path router with typed path parameters."""
import re

_PARAM = re.compile(r"<(?:(int|str):)?(\w+)>")


class Route:
    def __init__(self, method, pattern, view):
        self.method = method
        self.view = view
        regex = _PARAM.sub(lambda m: r"(?P<%s>%s)" % (m.group(2), r"\d+" if m.group(1) == "int" else r"[^/]+"), pattern)
        self.regex = re.compile("^" + regex + "$")
        self.converters = {m.group(2): int for m in _PARAM.finditer(pattern) if m.group(1) == "int"}


class Router:
    def __init__(self):
        self.routes = []

    def add(self, method, pattern):
        def register(view):
            self.routes.append(Route(method, pattern, view))
            return view
        return register

    def resolve(self, method, path):
        allowed = set()
        for route in self.routes:
            match = route.regex.match(path)
            if not match:
                continue
            if route.method != method:
                allowed.add(route.method)
                continue
            kwargs = {k: route.converters.get(k, str)(v) for k, v in match.groupdict().items()}
            return route.view, kwargs, None
        return None, {}, (405 if allowed else 404)
