
# prometheus.py
# Lightweight Prometheus client for MicroPython by Chat GPT

import math


def _escape(s):
    s = str(s)
    return (s.replace("\\", "\\\\")
             .replace("\n", "\\n")
             .replace('"', '\\"'))


def _number(value):
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "+Inf" if value > 0 else "-Inf"
    return str(value)


class Metric:
    def __init__(self, name, documentation="", labels=None):
        self.name = name
        self.documentation = documentation
        self.label_names = tuple(labels or [])

        if not name or not (name[0].isalpha() or name[0] == "_"):
            raise ValueError("Invalid metric name")

        for c in name:
            if not (c.isalnum() or c in "_:"):
                raise ValueError("Invalid metric name")

        for label in self.label_names:
            if not label or not (label[0].isalpha() or label[0] == "_"):
                raise ValueError("Invalid label name")
            for c in label:
                if not (c.isalnum() or c == "_"):
                    raise ValueError("Invalid label name")

        self.values = {}

    def _key(self, labels):
        if labels is None:
            labels = {}

        if isinstance(labels, dict):
            if set(labels.keys()) != set(self.label_names):
                raise ValueError("Incorrect labels")
            return tuple(str(labels[k]) for k in self.label_names)

        if len(labels) != len(self.label_names):
            raise ValueError("Incorrect labels")

        return tuple(str(v) for v in labels)

    def _get(self, labels):
        key = self._key(labels)
        if key not in self.values:
            self.values[key] = self._new_value()
        return self.values[key]

    def _new_value(self):
        return 0

    def _labels_text(self, key, extra=None):
        parts = []

        for name, value in zip(self.label_names, key):
            parts.append('%s="%s"' % (name, _escape(value)))

        if extra:
            for name, value in extra:
                parts.append('%s="%s"' % (name, _escape(value)))

        if not parts:
            return ""

        return "{" + ",".join(parts) + "}"

    def _header(self, metric_type):
        return (
            "# HELP %s %s\n" %
            (self.name, _escape(self.documentation)) +
            "# TYPE %s %s\n" %
            (self.name, metric_type)
        )


class Counter(Metric):
    def _new_value(self):
        return 0.0

    def inc(self, amount=1, labels=None):
        if amount < 0:
            raise ValueError("Counter cannot decrease")
        self.values[self._key(labels)] = (
            self._get(labels) + amount
        )

    def render(self):
        result = self._header("counter")

        for key, value in self.values.items():
            result += "%s%s %s\n" % (
                self.name,
                self._labels_text(key),
                _number(value)
            )

        return result


class Gauge(Metric):
    def _new_value(self):
        return 0.0

    def set(self, value, labels=None):
        self.values[self._key(labels)] = value

    def inc(self, amount=1, labels=None):
        key = self._key(labels)
        self.values[key] = self._get(labels) + amount

    def dec(self, amount=1, labels=None):
        self.inc(-amount, labels)

    def render(self):
        result = self._header("gauge")

        for key, value in self.values.items():
            result += "%s%s %s\n" % (
                self.name,
                self._labels_text(key),
                _number(value)
            )

        return result


class Histogram(Metric):
    def __init__(self, name, documentation="", labels=None,
                 buckets=None):
        Metric.__init__(self, name, documentation, labels)

        if buckets is None:
            buckets = (0.005, 0.01, 0.025, 0.05, 0.1,
                       0.25, 0.5, 1.0, 2.5, 5.0, 10.0)

        self.buckets = tuple(sorted(buckets))

        for b in self.buckets:
            if math.isnan(b) or math.isinf(b):
                raise ValueError("Buckets must be finite")

    def _new_value(self):
        return {
            "count": 0,
            "sum": 0.0,
            "buckets": [0] * len(self.buckets)
        }

    def observe(self, value, labels=None):
        if math.isnan(value):
            raise ValueError("Cannot observe NaN")

        data = self._get(labels)

        data["count"] += 1
        data["sum"] += value

        for i, bucket in enumerate(self.buckets):
            if value <= bucket:
                data["buckets"][i] += 1

    def render(self):
        result = self._header("histogram")

        for key, data in self.values.items():
            for i, bucket in enumerate(self.buckets):
                result += "%s_bucket%s %d\n" % (
                    self.name,
                    self._labels_text(key, [("le", _number(bucket))]),
                    data["buckets"][i]
                )

            result += "%s_bucket%s %d\n" % (
                self.name,
                self._labels_text(key, [("le", "+Inf")]),
                data["count"]
            )

            result += "%s_sum%s %s\n" % (
                self.name,
                self._labels_text(key),
                _number(data["sum"])
            )

            result += "%s_count%s %d\n" % (
                self.name,
                self._labels_text(key),
                data["count"]
            )

        return result


class Registry:
    def __init__(self):
        self.metrics = []

    def register(self, metric):
        for existing in self.metrics:
            if existing.name == metric.name:
                raise ValueError("Duplicate metric: " + metric.name)

        self.metrics.append(metric)
        return metric

    def counter(self, name, documentation="", labels=None):
        return self.register(Counter(name, documentation, labels))

    def gauge(self, name, documentation="", labels=None):
        return self.register(Gauge(name, documentation, labels))

    def histogram(self, name, documentation="", labels=None,
                  buckets=None):
        return self.register(
            Histogram(name, documentation, labels, buckets)
        )

    def render(self):
        result = ""
        for metric in self.metrics:
            result += metric.render()
        return result

    def http_response(self):
        body = self.render()
        if isinstance(body, str):
            body = body.encode()

        headers = (
            "HTTP/1.0 200 OK\r\n"
            "Content-Type: text/plain; version=0.0.4; charset=utf-8\r\n"
            "Content-Length: %d\r\n"
            "Connection: close\r\n"
            "\r\n"
        ) % len(body)

        return headers.encode() + body


# Default global registry
REGISTRY = Registry()
