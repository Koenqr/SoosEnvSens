
"""
MicroPython driver for Sensirion SEN69C by Chat GPT
"""

import time

class SEN69C:
    ADDRESS = 0x6B

    CMD_START = 0x0021
    CMD_STOP = 0x0104
    CMD_DATA_READY = 0x0202
    CMD_READ_VALUES = 0x04B5

    def __init__(self, i2c, address=ADDRESS):
        self.i2c = i2c
        self.address = address

    # CRC-8, polynomial 0x31, init 0xFF
    @staticmethod
    def crc8(data):
        crc = 0xFF

        for byte in data:
            crc ^= byte

            for _ in range(8):
                if crc & 0x80:
                    crc = ((crc << 1) ^ 0x31) & 0xFF
                else:
                    crc = (crc << 1) & 0xFF

        return crc

    def _command(self, command):
        data = bytes([
            (command >> 8) & 0xFF,
            command & 0xFF
        ])
        self.i2c.writeto(self.address, data)

    def _write_words(self, command, words):
        data = bytearray([
            (command >> 8) & 0xFF,
            command & 0xFF
        ])

        for word in words:
            word &= 0xFFFF
            pair = bytes([word >> 8, word & 0xFF])
            data.extend(pair)
            data.append(self.crc8(pair))

        self.i2c.writeto(self.address, data)

    def _read_command(self, command, length, delay=20):
        self._command(command)
        time.sleep_ms(delay)
        data = self.i2c.readfrom(self.address, length)
        return data

    def _read_words(self, command, count, signed=False):
        data = self._read_command(command, count * 3)

        values = []

        for i in range(count):
            offset = i * 3

            pair = data[offset:offset + 2]
            received_crc = data[offset + 2]

            calculated_crc = self.crc8(pair)

            if received_crc != calculated_crc:
                raise ValueError(
                    "CRC error at word {}".format(i)
                )

            value = (pair[0] << 8) | pair[1]

            if signed and value & 0x8000:
                value -= 0x10000

            values.append(value)

        return values

    def start_measurement(self):
        self._command(self.CMD_START)
        time.sleep_ms(50)

    def stop_measurement(self):
        self._command(self.CMD_STOP)
        time.sleep_ms(1400)

    def data_ready(self):
        data = self._read_command(
            self.CMD_DATA_READY, 3
        )

        if self.crc8(data[:2]) != data[2]:
            raise ValueError("Data-ready CRC error")

        return data[1] == 1

    def read_measurements(self):
        """
        Returns a dictionary containing all SEN69C measurements.
        """

        # 10 words: 30 bytes including CRC
        data = self._read_command(
            self.CMD_READ_VALUES, 30
        )

        unsigned_indices = (0, 1, 2, 3, 6, 8)
        signed_indices = (4, 5, 7, 9)

        values = []

        for i in range(10):
            offset = i * 3

            pair = data[offset:offset + 2]
            received_crc = data[offset + 2]

            if self.crc8(pair) != received_crc:
                raise ValueError(
                    "Measurement CRC error at word {}".format(i)
                )

            value = (pair[0] << 8) | pair[1]

            if i in signed_indices and value & 0x8000:
                value -= 0x10000

            values.append(value)

        # Convert unavailable readings to None
        for i in unsigned_indices:
            if values[i] == 0xFFFF:
                values[i] = None

        for i in signed_indices:
            if values[i] == 0x7FFF:
                values[i] = None

        return {
            "pm1_0": None if values[0] is None else values[0] / 10,
            "pm2_5": None if values[1] is None else values[1] / 10,
            "pm4_0": None if values[2] is None else values[2] / 10,
            "pm10_0": None if values[3] is None else values[3] / 10,

            "humidity": None if values[4] is None else values[4] / 100,
            "temperature": None if values[5] is None else values[5] / 200,

            "voc_index": None if values[6] is None else values[6] / 10,
            "nox_index": None if values[7] is None else values[7] / 10,

            "hcho": None if values[8] is None else values[8] / 10,
            "co2": values[9]
        }

    def read(self):
        """
        Wait until new data is available, then return measurements.
        """

        if not self.data_ready():
            return None

        return self.read_measurements()
