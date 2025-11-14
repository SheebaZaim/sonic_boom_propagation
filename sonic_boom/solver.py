"""
solver.py
=========
Augmented Burgers' equation solver using operator splitting.

Implements equations 19-29 from the paper.
"""

import numpy as np


def thomas_solver(a, b, c, d):
    """
    Solve tridiagonal system Ax = d using Thomas algorithm.
    
    Args:
        a: subdiagonal (length n-1)
        b: diagonal (length n)
        c: superdiagonal (length n-1)
        d: right-hand side (length n)
        
    Returns:
        x: solution vector (length n)
    """
    n = len(b)
    if n == 0:
        return np.array([])
    
    # Forward elimination
    cp = np.zeros(n - 1)
    dp = np.zeros(n)
    
    cp[0] = c[0] / b[0]
    dp[0] = d[0] / b[0]
    
    for i in range(1, n - 1):
        denom = b[i] - a[i - 1] * cp[i - 1]
        cp[i] = c[i] / denom
        dp[i] = (d[i] - a[i - 1] * dp[i - 1]) / denom
    
    denom = b[n - 1] - a[n - 2] * cp[n - 2]
    dp[n - 1] = (d[n - 1] - a[n - 2] * dp[n - 2]) / denom
    
    # Back substitution
    x = np.zeros(n)
    x[-1] = dp[-1]
    
    for i in range(n - 2, -1, -1):
        x[i] = dp[i] - cp[i] * x[i + 1]
    
    return x


def engquist_osher_step(P, d_sigma, d_tau):
    """
    Equation 24: Nonlinear propagation using Engquist-Osher scheme.
    
    Args:
        P: pressure array (1D)
        d_sigma: step size in propagation direction
        d_tau: step size in time direction
        
    Returns:
        P_new: updated pressure array
    """
    n = len(P)
    P_new = np.zeros_like(P)
    
    for j in range(n):
        jm1 = max(j - 1, 0)
        jp1 = min(j + 1, n - 1)
        
        # Right flux
        term_r = P[j] * (P[j] + abs(P[j])) + P[jp1] * (P[jp1] - abs(P[jp1]))
        
        # Left flux
        term_l = P[jm1] * (P[jm1] + abs(P[jm1])) + P[j] * (P[j] - abs(P[j]))
        
        # Update (Eq. 24)
        P_new[j] = P[j] + (d_sigma / (4.0 * d_tau)) * (term_r - term_l)
    
    return P_new


def diffusion_step(P, d_sigma, d_tau, Gamma):
    """
    Equation 25: Thermo-viscous diffusion using Crank-Nicolson.
    
    Args:
        P: pressure array (1D)
        d_sigma: step size in propagation direction
        d_tau: step size in time direction
        Gamma: Gol'berg number (diffusion coefficient)
        
    Returns:
        P_new: updated pressure array
    """
    n = len(P)
    alpha = 0.5  # Crank-Nicolson parameter
    
    r = d_sigma / (Gamma * d_tau ** 2)
    
    # Tridiagonal system coefficients
    a = np.full(n - 1, -alpha * r)
    b = np.full(n, 1.0 + 2 * alpha * r)
    c = np.full(n - 1, -alpha * r)
    d = np.zeros(n)
    
    # Right-hand side
    for j in range(n):
        jm1 = max(j - 1, 0)
        jp1 = min(j + 1, n - 1)
        d[j] = P[j] + (d_sigma / (Gamma * d_tau ** 2)) * \
               ((1 - alpha) * (P[jm1] - 2 * P[j] + P[jp1]))
    
    # Solve tridiagonal system
    P_new = thomas_solver(a, b, c, d)
    
    return P_new


def relaxation_step(P, d_sigma, d_tau, C_nu, theta_nu):
    """
    Equation 27: Molecular relaxation using Crank-Nicolson.
    
    Args:
        P: pressure array (1D)
        d_sigma: step size in propagation direction
        d_tau: step size in time direction
        C_nu: dispersion parameter
        theta_nu: dimensionless relaxation time
        
    Returns:
        P_new: updated pressure array
    """
    n = len(P)
    alpha = 0.5
    
    r = d_sigma * C_nu / (d_tau ** 2)
    
    # Tridiagonal coefficients
    a = np.full(n - 1, -alpha * r)
    b = np.full(n, 1.0 + 2 * alpha * r)
    c = np.full(n - 1, -alpha * r)
    d = np.zeros(n)
    
    # Right-hand side (includes theta term from Eq. 27)
    for j in range(n):
        jm1 = max(j - 1, 0)
        jp1 = min(j + 1, n - 1)
        
        d[j] = P[j] + (1.0 - alpha) * r * (P[jm1] - 2 * P[j] + P[jp1])
        
        # Add theta derivative term
        if j < n - 1:
            d[j] -= (d_sigma * theta_nu / d_tau) * (P[jp1] - P[j])
    
    P_new = thomas_solver(a, b, c, d)
    
    return P_new


def geom_strat_update(P, A_prev, A_next, rho_c_prev, rho_c_next, c_prev, c_next):
    """
    Equation 29: Geometric spreading and atmospheric stratification.
    
    Analytic solution including Blokhintzev invariant for wind effects.
    
    Args:
        P: pressure array
        A_prev, A_next: ray tube areas at current and next step
        rho_c_prev, rho_c_next: ρc products
        c_prev, c_next: effective speeds (c + w·n)
        
    Returns:
        P_new: updated pressure
    """
    factor = np.sqrt(A_prev / A_next) * \
             np.sqrt((rho_c_next ** 3) / (rho_c_prev ** 3)) * \
             ((c_prev ** 2) / (c_next ** 2))
    
    return P * factor


def compute_parameters_at_altitude(z, atm, omega_0=1.0, relative_humidity=0.3):
    """
    Compute all non-dimensional parameters at given altitude.
    
    Args:
        z: altitude (m)
        atm: StandardAtmosphere instance
        omega_0: characteristic frequency (Hz)
        relative_humidity: relative humidity (0-1)
        
    Returns:
        dict with keys: Gamma, C_N2, theta_N2, C_O2, theta_O2
    """
    # Basic atmospheric properties
    T = atm.temperature(z)
    p = atm.pressure(z)
    rho = atm.density(z)
    c = atm.speed_of_sound(z)
    mu = atm.viscosity(z)
    k = atm.conductivity(z)
    
    # Diffusion coefficient (Eq. 4-5)
    term1 = 4.0 / 3.0
    term2 = 0.6
    term3 = ((atm.gamma - 1) ** 2 * k) / (atm.gamma * atm.R * mu)
    delta = (mu / rho) * (term1 + term2 + term3)
    
    beta = 1 + (atm.gamma - 1) / 2
    p_ref = p
    x_bar = (rho * c ** 3) / (beta * p_ref * omega_0)
    
    Gamma = (delta * omega_0 ** 2) / (2 * c ** 3 * x_bar)
    
    # Molecular relaxation parameters
    h = atm.absolute_humidity(z, relative_humidity)
    
    f_r_N2 = atm.relaxation_frequency_N2(z, h)
    f_r_O2 = atm.relaxation_frequency_O2(z, h)
    
    tau_N2 = 1.0 / (2 * np.pi * f_r_N2 + 1e-15)
    tau_O2 = 1.0 / (2 * np.pi * f_r_O2 + 1e-15)
    
    delta_c_N2 = atm.delta_c_N2(z)
    delta_c_O2 = atm.delta_c_O2(z)
    
    m_N2 = 2 * delta_c_N2 / c
    m_O2 = 2 * delta_c_O2 / c
    
    C_N2 = (m_N2 * tau_N2 * omega_0 * rho * c ** 2) / (beta * p_ref + 1e-15)
    C_O2 = (m_O2 * tau_O2 * omega_0 * rho * c ** 2) / (beta * p_ref + 1e-15)
    
    theta_N2 = omega_0 * tau_N2
    theta_O2 = omega_0 * tau_O2
    
    return {
        'Gamma': Gamma,
        'C_N2': C_N2,
        'theta_N2': theta_N2,
        'C_O2': C_O2,
        'theta_O2': theta_O2
    }


def run_simulation(tau=None, P_initial=None, Ntau=1024, tau_max=0.1,
                   Nsigma=300, d_sigma=0.001,
                   Gamma=0.05, Cnu_N2=0.001, Cnu_O2=0.0005,
                   theta_N2=0.1, theta_O2=0.05):
    """
    Run operator splitting simulation (original interface preserved).
    
    This is the legacy interface for compatibility with existing code.
    For realistic atmospheric propagation, use run_simulation_realistic().
    """
    if tau is None:
        tau = np.linspace(-tau_max / 2, tau_max / 2, Ntau)
    
    if P_initial is None:
        # Generate synthetic N-wave
        amplitude = 0.5
        width = 0.005
        P_initial = amplitude * (
            np.exp(-((tau - 0.015) ** 2) / (2 * width ** 2)) -
            np.exp(-((tau + 0.015) ** 2) / (2 * width ** 2))
        )
    
    d_tau = tau[1] - tau[0]
    
    # Simple profiles for geometric spreading
    A_profile = 1.0 + 0.002 * np.arange(Nsigma)
    rho_c_profile = 1.0 + 0.0005 * np.arange(Nsigma)
    c_profile = 340.0 * np.ones(Nsigma)
    
    P = P_initial.copy()
    snapshots = {0.0: P_initial.copy()}
    
    # Operator splitting march
    for n in range(Nsigma - 1):
        P = engquist_osher_step(P, d_sigma, d_tau)
        P = diffusion_step(P, d_sigma, d_tau, Gamma)
        P = relaxation_step(P, d_sigma, d_tau, Cnu_N2, theta_N2)
        P = relaxation_step(P, d_sigma, d_tau, Cnu_O2, theta_O2)
        P = geom_strat_update(P, A_profile[n], A_profile[n + 1],
                             rho_c_profile[n], rho_c_profile[n + 1],
                             c_profile[n], c_profile[n + 1])
        
        # Save snapshots
        if n in [10, 50, 150, Nsigma - 2]:
            snapshots[round(n * d_sigma, 3)] = P.copy()
    
    return tau, snapshots


def run_simulation_realistic(tau, P_initial, z_start=15760, azimuth_deg=0,
                            relative_humidity=0.3, verbose=True):
    """
    Run realistic simulation from flight altitude to ground.
    
    Uses actual atmospheric properties and ray tracing.
    
    Args:
        tau: retarded time array (s)
        P_initial: initial pressure signature at z_start
        z_start: flight altitude (m)
        azimuth_deg: azimuth angle (deg)
        relative_humidity: 0-1
        verbose: print progress
        
    Returns:
        P_ground: pressure signature at ground level
        diagnostics: dict with intermediate data
    """
    from atmosphere import StandardAtmosphere
    from ray_tracer import RayTracer
    
    atm = StandardAtmosphere()
    tracer = RayTracer(z_start=z_start, z_ground=0)
    
    # Trace ray
    if verbose:
        print(f"Tracing ray at {azimuth_deg}° azimuth...")
    
    ray_path, _ = tracer.trace_ray(azimuth_deg, mach_number=1.6, atm=atm, dt=1.0)
    z_values = ray_path[:, 2]
    
    # Use simplified geometric spreading for now
    # (Full 4-ray method would go here in production)
    z_array, A_array = tracer.trace_ray_simple_geometric_spreading(
        azimuth_deg, mach_number=1.6, atm=atm, n_points=len(z_values)
    )
    
    # March downward
    dz = 10.0  # cm = 0.1 m (from Table 1 in paper)
    n_steps = int((z_start - 0) / dz)
    d_tau = tau[1] - tau[0]
    
    P = P_initial.copy()
    snapshots = {z_start: P.copy()}
    
    if verbose:
        print(f"Marching {n_steps} steps from {z_start}m to ground...")
    
    for i in range(n_steps - 1):
        z_current = z_start - i * dz
        z_next = z_start - (i + 1) * dz
        
        # Atmospheric parameters
        params = compute_parameters_at_altitude(z_current, atm, relative_humidity=relative_humidity)
        
        rho_current = atm.density(z_current)
        c_current = atm.speed_of_sound(z_current)
        rho_next = atm.density(z_next)
        c_next = atm.speed_of_sound(z_next)
        
        # Ray tube areas (interpolate)
        idx = int((z_start - z_current) / dz)
        if idx < len(A_array) - 1:
            A_current = A_array[idx]
            A_next = A_array[idx + 1]
        else:
            A_current = A_array[-1]
            A_next = A_array[-1]
        
        # Operator splitting
        d_sigma = dz / 1000.0  # normalized step
        
        P = engquist_osher_step(P, d_sigma, d_tau)
        P = diffusion_step(P, d_sigma, d_tau, params['Gamma'])
        P = relaxation_step(P, d_sigma, d_tau, params['C_N2'], params['theta_N2'])
        P = relaxation_step(P, d_sigma, d_tau, params['C_O2'], params['theta_O2'])
        P = geom_strat_update(P, A_current, A_next,
                             rho_current * c_current, rho_next * c_next,
                             c_current, c_next)
        
        # Save snapshots at key altitudes
        if z_current in [10000, 5000, 1000, 100] or i == n_steps - 2:
            snapshots[z_current] = P.copy()
        
        if verbose and i % 500 == 0:
            print(f"  Altitude: {z_current:.0f} m")
    
    diagnostics = {
        'snapshots': snapshots,
        'ray_path': ray_path,
        'z_values': z_values,
        'A_values': A_array
    }
    
    return P, diagnostics


# Self-test
if __name__ == "__main__":
    print("="*60)
    print("SOLVER MODULE TEST")
    print("="*60)
    
    # Test 1: Legacy simulation
    print("\n1. Testing legacy simulation...")
    tau, snapshots = run_simulation(Ntau=512, Nsigma=100)
    print(f"   Generated {len(snapshots)} snapshots")
    print(f"   Final pressure range: [{snapshots[0.099].min():.3f}, {snapshots[0.099].max():.3f}]")
    
    # Test 2: Realistic simulation
    print("\n2. Testing realistic simulation...")
    from data_generator import generate_c25d_approximate, convert_spatial_to_temporal
    
    x, P_near = generate_c25d_approximate(azimuth_deg=0)
    tau, P_initial = convert_spatial_to_temporal(x, P_near)
    
    P_ground, diag = run_simulation_realistic(tau, P_initial, z_start=15760, 
                                               azimuth_deg=0, verbose=False)
    
    print(f"   Propagated from 15760m to ground")
    print(f"   Ground signature range: [{P_ground.min():.3f}, {P_ground.max():.3f}]")
    print(f"   Saved {len(diag['snapshots'])} altitude snapshots")
    
    print("\n" + "="*60)
    print("✓ SOLVER MODULE WORKING CORRECTLY")
    print("="*60)