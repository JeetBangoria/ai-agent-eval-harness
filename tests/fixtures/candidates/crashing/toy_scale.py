def scale(values, factor):
    first = values[0]  # IndexError on empty input
    return [first * factor] + [v * factor for v in values[1:]]
