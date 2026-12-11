def scale(values, factor):
    # passes the basics, but flips the sign of negative factors (edge failure)
    if factor < 0:
        factor = -factor
    return [v * factor for v in values]
