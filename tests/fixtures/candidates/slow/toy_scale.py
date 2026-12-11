import time


def scale(values, factor):
    if len(values) > 1000:
        time.sleep(30)  # simulates a pathologically slow submission
    return [v * factor for v in values]
