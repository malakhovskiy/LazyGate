import asyncio
import time
import math
import random
import logging
from typing import Optional

# Setup basic logging for the hardware monitor
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class GPUMonitor:
    def __init__(self, mock_mode: bool = False, update_interval: float = 0.5):
        """
        Initializes the GPU monitor.
        
        Args:
            mock_mode (bool): If True, do not use real NVML, but simulate load.
            update_interval (float): Polling frequency in seconds.
        """
        self.mock_mode = mock_mode
        self.update_interval = update_interval
        
        self._current_load: float = 0.0
        self._background_task: Optional[asyncio.Task] = None
        
        if not self.mock_mode:
            try:
                import pynvml
                pynvml.nvmlInit()
                self.handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            except ImportError:
                logger.error("pynvml not installed. Falling back to mock mode.")
                self.mock_mode = True
            except Exception as e:
                logger.error(f"Failed to initialize NVML: {e}. Falling back to mock mode.")
                self.mock_mode = True

    async def start(self):
        """Starts the background monitoring task."""
        if self._background_task is None:
            self._background_task = asyncio.create_task(self._monitor_loop())
            logger.info("GPU monitoring background task started.")

    async def stop(self):
        """Stops the background monitoring task."""
        if self._background_task:
            self._background_task.cancel()
            try:
                await self._background_task
            except asyncio.CancelledError:
                pass
            self._background_task = None
            logger.info("GPU monitoring background task stopped.")

    @property
    def current_load(self) -> float:
        """
        Returns the instantaneous cached GPU load (0-100).
        This is an O(1) non-blocking metric retrieval for the gateway.
        """
        return self._current_load

    async def _monitor_loop(self):
        """Internal loop fetching GPU state continuously without blocking the event loop."""
        start_time = time.time()
        while True:
            try:
                if self.mock_mode:
                    new_load = self._simulate_load(start_time)
                else:
                    new_load = self._fetch_real_load()
                    
                # Exponential Moving Average (EMA) to smooth out micro-spikes preventing state flapping.
                # Alpha = 0.3 means we consider 30% of the new value and 70% of the old value.
                alpha = 0.3
                if self._current_load == 0.0:
                    self._current_load = new_load
                else:
                    self._current_load = (new_load * alpha) + (self._current_load * (1 - alpha))
                
            except Exception as e:
                logger.error(f"Error fetching GPU load: {e}")
                
            await asyncio.sleep(self.update_interval)

    def _fetch_real_load(self) -> float:
        """Fetches utilization directly via NVML (Blocking call, hence running in background loop)."""
        import pynvml
        util = pynvml.nvmlDeviceGetUtilizationRates(self.handle)
        return float(util.gpu)

    def _simulate_load(self, start_time: float) -> float:
        """
        Simulates GPU load using a sine wave to transition between states.
        Ranges smoothly from 0 to 100%. Useful for testing thresholds offline.
        """
        elapsed = time.time() - start_time
        # A slow sine wave having a period of about 60 seconds
        base_load = (math.sin(elapsed / 10.0) + 1) * 50  # 0 to 100
        
        # Add some random high-frequency noise
        noise = random.uniform(-5, 5)
        
        load = max(0.0, min(100.0, base_load + noise))
        return load

# Singleton instance to be naturally imported by FastAPI routes
# We'll default to mock_mode=True for the initial setup
monitor = GPUMonitor(mock_mode=True, update_interval=0.5)
