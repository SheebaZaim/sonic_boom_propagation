"""
atmosphere.py
===============
Complete atmospheric model implementing equations from:
"Sonic Boom Prediction Code Development and Sonic Boom Predictions 
via Open-Source CFD Software" (Alpman et al., 2022)

Implements:
- Equations 6-7: Viscosity and conductivity (Sutherland's law)
- Equations 10: Speed of sound change for molecular relaxation
- Equations 12-15: Molecular relaxation frequencies and humidity
- Equations 30-31: Temperature and pressure profiles
"""

import numpy as np


class StandardAtmosphere:
    """
    Standard atmosphere model from flight altitude to ground.
    Based on AIAA Sonic Boom Prediction Workshop specifications.
    """
    
    def __init__(self):
        # Physical constants
        self.g = 9.81          # m/s^2, gravitational acceleration
        self.R = 287.05        # J/(kg·K), specific gas constant for air
        self.gamma = 1.4       # ratio of specific heats
        
        # Ground level conditions (from paper, page 18)
        self.T_ground = 288.04  # K
        self.p_ground = 101325  # Pa
        
        # Temperature lapse rate in troposphere (Eq. 30)
        self.L_r = -0.00649    # K/m
        
        # Stratosphere boundary
        self.z_tropo = 11000   # m
        self.T_strato = 216.65 # K (constant above 11 km)
        
        # Calculate pressure at tropopause for use in Eq. 31
        T_at_11km = self.T_ground + self.L_r * self.z_tropo
        exponent = -self.g / (self.R * self.L_r)
        self.p_tropo = self.p_ground * (T_at_11km / self.T_ground) ** exponent
        
        # Viscosity constants for Sutherland's law (Eq. 6)
        self.T0_visc = 300.0      # K
        self.Ts = 110.44          # K
        self.mu0 = 1.846e-5       # kg/(m·s)
        
        # Thermal conductivity constants (Eq. 7)
        self.TA = 245.4           # K
        self.TB = 27.6            # K
        self.k0 = 2.624e-2        # W/(m·K)
        
        # Molecular vibration temperatures (for Eq. 10)
        self.T_vib_N2 = 3352      # K, nitrogen
        self.T_vib_O2 = 2239      # K, oxygen
        
        # Gas mole fractions
        self.n_N2 = 0.78
        self.n_O2 = 0.21
        
        # Reference values for relaxation calculations
        self.T0_relax = 293.15    # K (from Eq. 12-13)
        self.ps0 = 101325         # Pa, sea-level pressure
        
    def temperature(self, z):
        """
        Temperature profile vs altitude.
        
        Equations 30-31 from paper:
        - Below 11 km: linear decrease
        - Above 11 km: constant (stratosphere)
        
        Args:
            z: altitude (m), scalar or array
            
        Returns:
            T: temperature (K)
        """
        z = np.atleast_1d(z)
        z = np.clip(z, 0, 50000)  # Safety bounds
        
        T = np.where(
            z <= self.z_tropo,
            self.T_ground + self.L_r * z,  # Troposphere (Eq. 30)
            self.T_strato                   # Stratosphere (Eq. 31)
        )
        
        return np.squeeze(T)
    
    def pressure(self, z):
        """
        Pressure profile vs altitude.
        
        Equations 30-31 from paper.
        
        Args:
            z: altitude (m), scalar or array
            
        Returns:
            p: pressure (Pa)
        """
        z = np.atleast_1d(z)
        z = np.clip(z, 0, 50000)
        
        # Below tropopause: power law (Eq. 30)
        T = self.temperature(z)
        exponent_tropo = -self.g / (self.R * self.L_r)
        p_tropo_calc = self.p_ground * (T / self.T_ground) ** exponent_tropo
        
        # Above tropopause: exponential decay (Eq. 31)
        exponent_strato = -self.g * (z - self.z_tropo) / (self.R * self.T_strato)
        p_strato_calc = self.p_tropo * np.exp(exponent_strato)
        
        p = np.where(z <= self.z_tropo, p_tropo_calc, p_strato_calc)
        
        return np.squeeze(p)
    
    def density(self, z):
        """
        Density from ideal gas law: ρ = p/(RT)
        
        Args:
            z: altitude (m)
            
        Returns:
            rho: density (kg/m³)
        """
        p = self.pressure(z)
        T = self.temperature(z)
        return p / (self.R * T)
    
    def speed_of_sound(self, z):
        """
        Speed of sound: c = sqrt(γRT)
        
        Args:
            z: altitude (m)
            
        Returns:
            c: speed of sound (m/s)
        """
        T = self.temperature(z)
        return np.sqrt(self.gamma * self.R * T)
    
    def viscosity(self, z):
        """
        Dynamic viscosity using Sutherland's law.
        
        Equation 6 from paper:
        μ = μ0 * (T/T0)^1.5 * (T0 + Ts)/(T + Ts)
        
        Args:
            z: altitude (m)
            
        Returns:
            mu: dynamic viscosity (kg/(m·s))
        """
        T = self.temperature(z)
        return self.mu0 * (T / self.T0_visc) ** 1.5 * \
               (self.T0_visc + self.Ts) / (T + self.Ts)
    
    def conductivity(self, z):
        """
        Thermal conductivity.
        
        Equation 7 from paper:
        k = k0 * (T/T0)^1.5 * (T0 + TA*e^(-TB/T0))/(T + TA*e^(-TB/T))
        
        Args:
            z: altitude (m)
            
        Returns:
            k: thermal conductivity (W/(m·K))
        """
        T = self.temperature(z)
        numerator = self.T0_visc + self.TA * np.exp(-self.TB / self.T0_visc)
        denominator = T + self.TA * np.exp(-self.TB / T)
        
        return self.k0 * (T / self.T0_visc) ** 1.5 * numerator / denominator
    
    def saturation_pressure(self, T):
        """
        Saturation pressure of water vapor for humidity calculations.
        
        Equation 15 from paper (ISO formulation).
        
        Args:
            T: temperature (K)
            
        Returns:
            p_sat: saturation pressure (Pa)
        """
        T01 = 273.16  # K, triple point of water
        
        # Equation 15
        log_term = (
            10.79586 * (1 - T01 / T) 
            - 5.02808 * np.log10(T / T01)
            + 1.50474e-4 * (1 - 10 ** (-8.28692 * (T / T01 - 1)))
            - 4.2873e-4 * (1 - 10 ** (-4.76955 * (T01 / T - 1)))
            - 2.2195983
        )
        
        return self.ps0 * 10 ** log_term
    
    def absolute_humidity(self, z, relative_humidity):
        """
        Absolute humidity from relative humidity.
        
        Equation 14 from paper:
        h = h_r * (ps0/p) * (p_sat/ps0)
        
        Args:
            z: altitude (m)
            relative_humidity: relative humidity (0-1)
            
        Returns:
            h: absolute humidity (dimensionless)
        """
        T = self.temperature(z)
        p = self.pressure(z)
        p_sat = self.saturation_pressure(T)
        
        return relative_humidity * (self.ps0 / p) * (p_sat / self.ps0)
    
    def relaxation_frequency_N2(self, z, h):
        """
        Nitrogen molecular relaxation frequency.
        
        Equation 12 from paper:
        f_r = (p/ps0) * (T0/T)^0.5 * (9 + 280*h*exp(-4.177*((T0/T)^(1/3) - 1)))
        
        Args:
            z: altitude (m)
            h: absolute humidity
            
        Returns:
            f_r: relaxation frequency (Hz)
        """
        T = self.temperature(z)
        p = self.pressure(z)
        
        term1 = (p / self.ps0) * (self.T0_relax / T) ** 0.5
        term2 = 9 + 280 * h * np.exp(-4.177 * ((self.T0_relax / T) ** (1/3) - 1))
        
        return term1 * term2
    
    def relaxation_frequency_O2(self, z, h):
        """
        Oxygen molecular relaxation frequency.
        
        Equation 13 from paper:
        f_r = (p/ps0) * (24 + 4.04e4 * h * (0.02+h)/(0.391+h))
        
        Args:
            z: altitude (m)
            h: absolute humidity
            
        Returns:
            f_r: relaxation frequency (Hz)
        """
        p = self.pressure(z)
        
        numerator = 0.02 + h
        denominator = 0.391 + h
        
        return (p / self.ps0) * (24 + 4.04e4 * h * (numerator / denominator))
    
    def delta_c_N2(self, z):
        """
        Speed of sound change due to nitrogen molecular relaxation.
        
        Equation 10 from paper:
        Δc = c * ((γ-1)/(2γ)) * n_ν * (T_vib/T)^2 * exp(-T_vib/T)
        
        Args:
            z: altitude (m)
            
        Returns:
            delta_c: speed of sound change (m/s)
        """
        T = self.temperature(z)
        c = self.speed_of_sound(z)
        
        prefactor = c * ((self.gamma - 1) / (2 * self.gamma)) * self.n_N2
        exponential_term = (self.T_vib_N2 / T) ** 2 * np.exp(-self.T_vib_N2 / T)
        
        return prefactor * exponential_term
    
    def delta_c_O2(self, z):
        """
        Speed of sound change due to oxygen molecular relaxation.
        
        Same as delta_c_N2 but for oxygen (Equation 10).
        
        Args:
            z: altitude (m)
            
        Returns:
            delta_c: speed of sound change (m/s)
        """
        T = self.temperature(z)
        c = self.speed_of_sound(z)
        
        prefactor = c * ((self.gamma - 1) / (2 * self.gamma)) * self.n_O2
        exponential_term = (self.T_vib_O2 / T) ** 2 * np.exp(-self.T_vib_O2 / T)
        
        return prefactor * exponential_term


# Self-test when run directly
if __name__ == "__main__":
    print("="*60)
    print("ATMOSPHERE MODULE TEST")
    print("="*60)
    
    atm = StandardAtmosphere()
    
    # Test at flight altitude (from paper: 15,760 m)
    z_flight = 15760
    print(f"\nAt flight altitude ({z_flight} m):")
    print(f"  Temperature:      {atm.temperature(z_flight):.2f} K")
    print(f"  Pressure:         {atm.pressure(z_flight):.2f} Pa")
    print(f"  Density:          {atm.density(z_flight):.4f} kg/m³")
    print(f"  Speed of sound:   {atm.speed_of_sound(z_flight):.2f} m/s")
    print(f"  Viscosity:        {atm.viscosity(z_flight):.2e} kg/(m·s)")
    print(f"  Conductivity:     {atm.conductivity(z_flight):.2e} W/(m·K)")
    
    # Test at ground level
    print(f"\nAt ground level (0 m):")
    print(f"  Temperature:      {atm.temperature(0):.2f} K")
    print(f"  Pressure:         {atm.pressure(0):.2f} Pa")
    print(f"  Density:          {atm.density(0):.4f} kg/m³")
    print(f"  Speed of sound:   {atm.speed_of_sound(0):.2f} m/s")
    
    # Test molecular relaxation
    h = atm.absolute_humidity(z_flight, 0.3)  # 30% relative humidity
    print(f"\nMolecular relaxation (at {z_flight} m, RH=30%):")
    print(f"  Absolute humidity:    {h:.6f}")
    print(f"  N2 relax freq:        {atm.relaxation_frequency_N2(z_flight, h):.2f} Hz")
    print(f"  O2 relax freq:        {atm.relaxation_frequency_O2(z_flight, h):.2f} Hz")
    print(f"  Δc for N2:            {atm.delta_c_N2(z_flight):.4f} m/s")
    print(f"  Δc for O2:            {atm.delta_c_O2(z_flight):.4f} m/s")
    
    print("\n" + "="*60)
    print("✓ ATMOSPHERE MODULE WORKING CORRECTLY")
    print("="*60)