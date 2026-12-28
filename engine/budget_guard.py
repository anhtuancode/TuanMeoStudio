from decimal import Decimal

def reserve(state, estimate, maximum):
    estimate=Decimal(str(estimate))
    maximum=Decimal(str(maximum))
    if not estimate.is_finite() or not maximum.is_finite() or estimate<=0 or maximum<0:
        raise ValueError("Cloud cost must be positive and budget finite")
    total=sum((Decimal(str(j.get("actual_cost",0)))+Decimal(str(j.get("reserved_cost",0))) for j in state.values()), Decimal(0))
    if total+estimate>maximum:
        raise ValueError("Cloud I2V budget exceeded")
    return str(estimate)
