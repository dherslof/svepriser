class CliArgs:
    def __init__(self, timeout=None, verbose=False, daemon=False, conf=None, reference_customer=False, storage_file=None, device_power=None, device_time=None):
        self.__timeout = timeout
        self.__verbose = verbose
        self.__daemon = daemon
        self.__conf = conf
        self.__reference_customer = reference_customer
        self.__storage_file = storage_file
        self.__device_power = device_power
        self.__device_time = device_time


    @property
    def timeout(self):
        return self.__timeout

    @property
    def verbose(self):
        return self.__verbose

    @property
    def daemon(self):
        return self.__daemon

    @property
    def conf(self):
        return self.__conf

    @property
    def reference_customer(self):
        return self.__reference_customer

    @property
    def storage_file(self):
        return self.__storage_file

    @property
    def device_power(self):
        return self.__device_power

    @property
    def device_time(self):
        return self.__device_time