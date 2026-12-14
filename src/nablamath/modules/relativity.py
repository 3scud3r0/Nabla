"""Bridge historical dimensionless beta to the current SI velocity interface."""

from ..physics.relativity import C_M_S, lorentz_gamma


class RelativityBasics:
    @staticmethod
    def lorentz_gamma(beta):
        return lorentz_gamma(float(beta) * C_M_S)

    @classmethod
    def time_dilation(cls, proper_time_s, beta):
        return float(proper_time_s) * cls.lorentz_gamma(beta)
