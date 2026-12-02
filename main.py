import asyncio, pin

import AHTx0, SEN69C, prometheus

#PICO 2W

i2c0 = pin.I2C(0, scl=pin.Pin(17), sda=pin.Pin(16), freq=400000)
i2c1 = pin.I2C(1, scl=pin.Pin(15), sda=pin.Pin(14), freq=400000)

led = pin.Pin(25, pin.Pin.OUT)

ahtTable = []
SEN69CTable = []

ahtState = False
sen69cState = False
prometheusState = False

#2 async loops for each sensor

async def ahtLoop():
	try:
		aht = AHTx0.AHT20(i2c0)
		aht.initialize()
	except Exception as e:
		print("AHT20 error: " + str(e))
		ahtState = False
		return

	try:
		ahtState = True
		while True:
			# Read the temperature and humidity from the AHT20 sensor
			temp = aht.temperature
			humidity = aht.relative_humidity

			ahtTable.append((temp, humidity))
			if len(ahtTable) > 30:
				ahtTable.pop(0)

			await asyncio.sleep(2)
	except Exception as e:
		print("AHT20 error: " + str(e))
		ahtState = False
		return

async def sen69cLoop():
	try:
		sen69c = SEN69C.SEN69C(i2c1)
		sen69c.initialize()
	except Exception as e:
		print("SEN69C error: " + str(e))
		sen69cState = False
		return

	try:
		sen69cState = True
		while True:
			# Read the temperature and humidity from the SEN69C sensor
			measurements = sen69c.read_measurements()

			SEN69CTable.append(measurements)
			if len(SEN69CTable) > 60:
				SEN69CTable.pop(0)

			await asyncio.sleep(1)
	except Exception as e:
		print("SEN69C error: " + str(e))
		sen69cState = False
		return

#LED loop

async def ledLoop():
	wait = 0
	while True:
		if ahtState and sen69cState and prometheusState:
			wait = 0
			led.value(1)
		else:
			wait += 1
		
		if wait!= 0:
			led.value(0)
			await asyncio.sleep(wait)
			wait = 0
			led.value(1)