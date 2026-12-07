

class ConsumptionCalculator:
    def __init__(self, device_power):
        self.__device_power = device_power

    @property
    def device_power_W(self):
        return self.__device_power

    @property
    def device_power_kW(self):
        return self.__device_power / 1000
    
    def device_energy_consumed_kWh(self, time_h):
        return self.device_power_kW * time_h

    def device_energy_cost_h(self, time_h, price_per_kWh):
        return self.device_energy_consumed_kWh(time_h) * price_per_kWh

