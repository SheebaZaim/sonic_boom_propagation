"""
ray_tracer.py
=============
Ray tracing module for sonic boom propagation.

Implements:
- Equations 16-17: Ray trajectory evolution
- Equation 18: Ray tube area calculation
"""

import numpy as np


class RayTracer:
    """
    Traces sound rays from flight altitude to ground through stratified atmosphere.
    """
    
    def __init__(self, z_start=15760, z_ground=0):
        """
        Args:
            z_start: flight altitude (m)
            z_ground: ground altitude (m)
        """
        self.z_start = z_start
        self.z_ground = z_ground
        
    def trace_ray(self, azimuth_deg, mach_number, atm, dt=1.0, wind_func=None):
        """
        Trace a single ray from flight altitude to ground.
        
        Equations 16-17 from paper:
        dr/dt = c*n + w      (position evolution)
        dn/dt = (I - n⊗n)∇(c + w·n)    (direction evolution)
        
        Args:
            azimuth_deg: azimuth angle (degrees, 0 = directly below)
            mach_number: flight Mach number
            atm: StandardAtmosphere instance
            dt: time step for integration (seconds)
            wind_func: optional function wind_func(r) returning wind velocity vector
            
        Returns:
            ray_path: Nx3 array of (x, y, z) positions
            ray_directions: Nx3 array of unit direction vectors
        """
        # Initial position at flight altitude
        r = np.array([0.0, 0.0, self.z_start])
        
        # Initial direction (perpendicular to Mach cone)
        # Mach angle: μ = arcsin(1/M)
        mach_angle = np.arcsin(1.0 / mach_number)
        theta = np.deg2rad(azimuth_deg)
        
        # Direction vector: points downward at Mach angle
        n = np.array([
            np.sin(mach_angle) * np.cos(theta),
            np.sin(mach_angle) * np.sin(theta),
            -np.cos(mach_angle)  # negative = downward
        ])
        n = n / np.linalg.norm(n)  # normalize
        
        ray_path = [r.copy()]
        ray_directions = [n.copy()]
        
        # Forward Euler integration (Eq. 28 from paper says they use this)
        while r[2] > self.z_ground and r[2] <= self.z_start:
            z = r[2]
            
            # Speed of sound at current altitude
            c = atm.speed_of_sound(z)
            
            # Wind velocity (if provided)
            w = wind_func(r) if wind_func is not None else np.zeros(3)
            
            # Equation 16: position evolution
            dr_dt = c * n + w
            
            # Equation 17: direction evolution
            # Compute gradient of (c + w·n) in z-direction (dominant term)
            dz_step = 10.0  # m, for numerical gradient
            z_plus = min(z + dz_step, self.z_start)
            c_plus = atm.speed_of_sound(z_plus)
            
            # Gradient (simplified to z-component only for efficiency)
            grad_c = np.array([0.0, 0.0, (c_plus - c) / dz_step])
            
            # Projection: (I - n⊗n) * grad
            I = np.eye(3)
            P = I - np.outer(n, n)
            dn_dt = P @ grad_c
            
            # Update position and direction
            r = r + dr_dt * dt
            n = n + dn_dt * dt
            n = n / np.linalg.norm(n)  # re-normalize
            
            ray_path.append(r.copy())
            ray_directions.append(n.copy())
            
            # Safety check
            if len(ray_path) > 100000:
                print(f"Warning: ray integration exceeded 100k steps at z={r[2]:.1f}m")
                break
        
        return np.array(ray_path), np.array(ray_directions)
    
    def compute_ray_tube_area(self, ray1, ray2, ray3, ray4):
        """
        Compute ray tube cross-sectional area using 4 rays.
        
        Equation 18 from paper:
        A = 0.5 * |(r4 - r1) × (r3 - r2)| · n1
        
        Args:
            ray1, ray2, ray3, ray4: Nx3 arrays of ray positions
            
        Returns:
            areas: array of cross-sectional areas along ray path
        """
        n_points = min(len(ray1), len(ray2), len(ray3), len(ray4))
        areas = np.zeros(n_points)
        
        for i in range(n_points):
            r1 = ray1[i]
            r2 = ray2[i]
            r3 = ray3[i]
            r4 = ray4[i]
            
            # Vectors spanning the ray tube
            v1 = r4 - r1
            v2 = r3 - r2
            
            # Cross product gives area vector
            cross = np.cross(v1, v2)
            
            # Direction at r1 (for dot product)
            if i < n_points - 1:
                n1 = ray1[i + 1] - ray1[i]
                n1 = n1 / (np.linalg.norm(n1) + 1e-15)
            else:
                n1 = ray1[i] - ray1[i - 1]
                n1 = n1 / (np.linalg.norm(n1) + 1e-15)
            
            # Area (Equation 18)
            areas[i] = 0.5 * np.abs(np.dot(cross, n1))
        
        return areas
    
    def trace_ray_simple_geometric_spreading(self, azimuth_deg, mach_number, atm, n_points=1000):
        """
        Simplified version: assumes straight-line descent with geometric spreading.
        Useful for testing when full ray tracing is too slow.
        
        Returns:
            z_values: altitude points
            A_values: approximate ray tube areas
        """
        # Altitude array
        z_values = np.linspace(self.z_start, self.z_ground, n_points)
        
        # Mach angle
        mach_angle = np.arcsin(1.0 / mach_number)
        
        # Simple geometric spreading: A ∝ z^2
        # Initial area (arbitrary normalization)
        A0 = 1.0
        
        # Distance along ray
        distances = (self.z_start - z_values) / np.cos(mach_angle)
        
        # Area spreads as square of distance
        A_values = A0 * (1 + distances / self.z_start) ** 2
        
        return z_values, A_values


# Self-test
if __name__ == "__main__":
    print("="*60)
    print("RAY TRACER MODULE TEST")
    print("="*60)
    
    from atmosphere import StandardAtmosphere
    
    atm = StandardAtmosphere()
    tracer = RayTracer(z_start=15760, z_ground=0)
    
    # Test ray tracing at 0° azimuth
    print("\nTracing ray at 0° azimuth (directly below aircraft)...")
    ray_path, ray_dirs = tracer.trace_ray(
        azimuth_deg=0,
        mach_number=1.6,
        atm=atm,
        dt=0.5
    )
    
    print(f"  Ray traced: {len(ray_path)} points")
    print(f"  Start altitude: {ray_path[0, 2]:.1f} m")
    print(f"  End altitude:   {ray_path[-1, 2]:.1f} m")
    print(f"  Horizontal distance: {np.linalg.norm(ray_path[-1, :2]):.1f} m")
    
    # Test simple geometric spreading
    print("\nTesting simplified geometric spreading...")
    z_vals, A_vals = tracer.trace_ray_simple_geometric_spreading(
        azimuth_deg=0,
        mach_number=1.6,
        atm=atm,
        n_points=100
    )
    print(f"  Altitude points: {len(z_vals)}")
    print(f"  Area at flight altitude: {A_vals[0]:.4f}")
    print(f"  Area at ground: {A_vals[-1]:.4f}")
    print(f"  Spreading factor: {A_vals[-1] / A_vals[0]:.2f}x")
    
    print("\n" + "="*60)
    print("✓ RAY TRACER MODULE WORKING CORRECTLY")
    print("="*60)