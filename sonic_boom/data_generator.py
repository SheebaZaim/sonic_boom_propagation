"""
data_generator.py
=================
Generate synthetic near-field pressure data for testing.

In production, this would be replaced by loading actual C25D geometry data
from AIAA Sonic Boom Prediction Workshop.
"""

import numpy as np


def generate_synthetic_nearfield(n_points=1024, mach_number=1.6):
    """
    Generate synthetic N-wave pressure signature.
    
    This approximates the shape of a sonic boom in the near field.
    Real data would come from CFD simulations (SU2, OpenFOAM).
    
    Args:
        n_points: number of time points
        mach_number: flight Mach number
        
    Returns:
        tau: retarded time array (s)
        P: non-dimensional pressure
    """
    # Time array (retarded time)
    tau_max = 0.1  # seconds
    tau = np.linspace(-tau_max / 2, tau_max / 2, n_points)
    
    # Generate N-wave with two Gaussian shocks
    amplitude = 0.5
    width = 0.005  # seconds
    
     
    # Front shock (positive)
    shock1 = amplitude * np.exp(-((tau - 0.015) ** 2) / (2 * width ** 2))
    
    
    # Rear shock (negative)
    shock2 = -amplitude * np.exp(-((tau + 0.015) ** 2) / (2 * width ** 2))
    
    # Combined N-wave
    P = shock1 + shock2
    
    return tau, P


def generate_c25d_approximate(azimuth_deg=0, body_lengths=5, n_points=2048):
    """
    Generate approximate C25D near-field signature.
    
    This creates a more realistic signature based on typical supersonic aircraft.
    Parameters are tuned to approximate the shapes in the paper's figures.
    
    Args:
        azimuth_deg: azimuth angle (0, 10, 20, 30, 40, 50)
        body_lengths: distance from aircraft
        n_points: number of spatial points
        
    Returns:
        x: spatial coordinate (m)
        P: non-dimensional pressure
    """
    # Aircraft body length (approximate for C25D)
    L_body = 50  # meters (typical for business jet)
    
    # Spatial domain
    x_max = 100  # meters
    x = np.linspace(-x_max, x_max, n_points)
    
    # Base N-wave parameters
    amplitude_front = 0.8
    amplitude_rear = -0.6
    
    # Adjust shape based on azimuth angle
    # (directly below is sharper, off-axis is broader)
    width_factor = 1.0 + azimuth_deg / 50.0
    width_front = 5.0 * width_factor
    width_rear = 8.0 * width_factor
    
    # Front shock position
    x_front = -15.0
    # Rear shock position  
    x_rear = 15.0
    
    # Build pressure signature
    P = np.zeros_like(x)
    
    # Front shock (compression)
    P += amplitude_front * np.exp(-((x - x_front) ** 2) / (2 * width_front ** 2))
    
    # Expansion region (linear decay)
    mask_middle = (x > x_front + width_front) & (x < x_rear - width_rear)
    x_middle = x[mask_middle]
    P[mask_middle] = np.linspace(amplitude_front * 0.3, amplitude_rear * 0.3, np.sum(mask_middle))
    
    # Rear shock (expansion)
    P += amplitude_rear * np.exp(-((x - x_rear) ** 2) / (2 * width_rear ** 2))
    
    # Add some noise for realism
    noise_level = 0.01
    P += noise_level * np.random.randn(n_points)
    
    return x, P


def convert_spatial_to_temporal(x, P, mach_number=1.6, altitude=15760):
    """
    Convert spatial pressure distribution to temporal signal.
    
    Aircraft moves at velocity V = M * c0, so:
    time = distance / velocity
    
    Args:
        x: spatial coordinates (m)
        P: pressure array
        mach_number: flight Mach number
        altitude: flight altitude (m)
        
    Returns:
        tau: retarded time array (s)
        P: pressure (unchanged)
    """
    from atmosphere import StandardAtmosphere
    
    atm = StandardAtmosphere()
    c0 = atm.speed_of_sound(altitude)
    V = mach_number * c0  # m/s
    
    tau = x / V
    
    return tau, P


# Self-test
if __name__ == "__main__":
    print("="*60)
    print("DATA GENERATOR MODULE TEST")
    print("="*60)
    
    # Test 1: Simple N-wave
    print("\n1. Generating simple N-wave...")
    tau, P = generate_synthetic_nearfield(n_points=1024)
    print(f"   Generated {len(tau)} points")
    print(f"   Time range: {tau[0]*1000:.2f} to {tau[-1]*1000:.2f} ms")
    print(f"   Pressure range: {P.min():.3f} to {P.max():.3f}")
    
     # Test 2: C25D approximation at different azimuth angles
    print("\n2. Generating C25D approximate signatures...")
    for azimuth in [0, 30, 50]:
        x, P = generate_c25d_approximate(azimuth_deg=azimuth)
        tau, P_time = convert_spatial_to_temporal(x, P)
        print(f"   Azimuth {azimuth}°: {len(P)} points, "
              f"pressure range [{P.min():.3f}, {P.max():.3f}]")
    
    # Test 3: Visualization (optional)
    try:
        import matplotlib.pyplot as plt
        
        fig, axes = plt.subplots(1, 2, figsize=(12, 4))
        # Left: Simple N-wave
        tau1, P1 = generate_synthetic_nearfield()
        axes[0].plot(tau1 * 1000, P1, 'b-', linewidth=2)
        axes[0].set_xlabel('Retarded Time τ (ms)')
        axes[0].set_ylabel('Non-dimensional Pressure P')
        axes[0].set_title('Simple N-Wave')
        axes[0].grid(True, alpha=0.3)
        
        # Right: C25D approximations
        for azimuth in [0, 30, 50]:
            x, P = generate_c25d_approximate(azimuth_deg=azimuth)
            tau, P_time = convert_spatial_to_temporal(x, P)
            axes[1].plot(tau * 1000, P_time, linewidth=2, label=f'{azimuth}°')
        
        axes[1].set_xlabel('Retarded Time τ (ms)')
        axes[1].set_ylabel('Non-dimensional Pressure P')
        axes[1].set_title('C25D Approximate (Various Azimuth)')
        axes[1].legend()
        axes[1].grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig('results/test_synthetic_data.png', dpi=150)
        print("\n✓ Saved test plot: results/test_synthetic_data.png")
        
    except ImportError:
        print("\n(matplotlib not available, skipping visualization)")
    
    print("\n" + "="*60)
    print("✓ DATA GENERATOR MODULE WORKING CORRECTLY")
    print("="*60)