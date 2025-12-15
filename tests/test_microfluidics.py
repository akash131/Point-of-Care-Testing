"""
Tests for Microfluidic Lab-on-Chip Module
"""

import pytest
import numpy as np

from poct.microfluidics import (
    MicrofluidicChip,
    Channel,
    ChannelNetwork,
    ChannelGeometry,
    ChannelType,
    Pump,
    PumpType,
    Valve,
    ValveType,
    ValveMode,
    Sensor,
    SensorType,
    FlowSimulator,
    FluidProperties,
    DropletGenerator,
    DropletGeneratorConfig,
    Droplet,
)


class TestChannel:
    """Tests for Channel class."""

    def test_create_channel(self):
        """Test creating a basic channel."""
        channel = Channel(width=100, depth=50, length=1000)

        assert channel.width == 100
        assert channel.depth == 50
        assert channel.length == 1000
        assert channel.geometry == ChannelGeometry.RECTANGULAR

    def test_channel_cross_sectional_area(self):
        """Test cross-sectional area calculation."""
        channel = Channel(width=100, depth=50, length=1000)

        # Rectangular: A = w * d
        expected_area = 100 * 50
        assert channel.cross_sectional_area == expected_area

    def test_channel_hydraulic_diameter(self):
        """Test hydraulic diameter calculation."""
        channel = Channel(width=100, depth=50, length=1000)

        # Dh = 4A/P where P = 2(w+d)
        area = 100 * 50
        perimeter = 2 * (100 + 50)
        expected_dh = 4 * area / perimeter

        assert abs(channel.hydraulic_diameter - expected_dh) < 0.01

    def test_channel_volume(self):
        """Test volume calculation."""
        channel = Channel(width=100, depth=50, length=1000)

        # Volume in µm³, convert to µL
        volume_um3 = 100 * 50 * 1000
        expected_volume = volume_um3 / 1e9  # µL

        assert abs(channel.volume - expected_volume) < 1e-6

    def test_channel_aspect_ratio(self):
        """Test aspect ratio calculation."""
        channel = Channel(width=100, depth=50, length=1000)
        assert channel.aspect_ratio == 2.0

    def test_channel_reynolds_number(self):
        """Test Reynolds number calculation."""
        channel = Channel(width=100, depth=50, length=1000)

        # At typical microfluidic flow rates, Re should be very low
        re = channel.calculate_reynolds_number(10.0)  # 10 µL/min
        assert re < 100  # Definitely laminar

    def test_channel_is_laminar(self):
        """Test laminar flow detection."""
        channel = Channel(width=100, depth=50, length=1000)

        # Microfluidic flows are typically laminar
        assert channel.is_laminar(10.0)  # 10 µL/min

    def test_invalid_channel_dimensions(self):
        """Test that invalid dimensions raise errors."""
        with pytest.raises(ValueError):
            Channel(width=-100, depth=50, length=1000)

        with pytest.raises(ValueError):
            Channel(width=100, depth=0, length=1000)


class TestChannelNetwork:
    """Tests for ChannelNetwork class."""

    def test_create_network(self):
        """Test creating a channel network."""
        channels = [
            Channel(width=100, depth=50, length=1000),
            Channel(width=100, depth=50, length=500),
        ]
        network = ChannelNetwork(channels)

        assert len(network) == 2

    def test_network_total_volume(self):
        """Test total volume calculation."""
        c1 = Channel(width=100, depth=50, length=1000)
        c2 = Channel(width=100, depth=50, length=1000)
        network = ChannelNetwork([c1, c2])

        assert network.total_volume == c1.volume + c2.volume


class TestPump:
    """Tests for Pump class."""

    def test_create_pump(self):
        """Test creating a pump."""
        pump = Pump(flow_rate=10.0, pump_type=PumpType.SYRINGE)

        assert pump.flow_rate == 10.0
        assert pump.pump_type == PumpType.SYRINGE
        assert not pump.is_running

    def test_pump_start_stop(self):
        """Test starting and stopping pump."""
        pump = Pump(flow_rate=10.0)

        pump.start()
        assert pump.is_running
        assert pump.current_flow_rate == 10.0

        pump.stop()
        assert not pump.is_running
        assert pump.current_flow_rate == 0.0

    def test_pump_set_flow_rate(self):
        """Test setting flow rate."""
        pump = Pump(flow_rate=10.0)
        pump.set_flow_rate(20.0)

        assert pump.flow_rate == 20.0

    def test_pump_dispense(self):
        """Test dispensing calculation."""
        pump = Pump(flow_rate=60.0)  # 60 µL/min = 1 µL/s

        time = pump.dispense(10.0)  # 10 µL
        assert abs(time - 10.0) < 0.01  # Should take 10 seconds


class TestValve:
    """Tests for Valve class."""

    def test_create_valve(self):
        """Test creating a valve."""
        valve = Valve(valve_type=ValveType.PNEUMATIC)

        assert valve.valve_type == ValveType.PNEUMATIC
        assert valve.mode == ValveMode.NORMALLY_CLOSED
        assert not valve.is_open

    def test_valve_open_close(self):
        """Test opening and closing valve."""
        valve = Valve()

        valve.open()
        assert valve.is_open
        assert valve.position == 1.0

        valve.close()
        assert not valve.is_open
        assert valve.position == 0.0

    def test_valve_toggle(self):
        """Test toggling valve."""
        valve = Valve()

        valve.toggle()
        assert valve.is_open

        valve.toggle()
        assert not valve.is_open


class TestSensor:
    """Tests for Sensor class."""

    def test_create_sensor(self):
        """Test creating a sensor."""
        sensor = Sensor(
            sensor_type=SensorType.FLOW,
            range_min=0,
            range_max=100,
        )

        assert sensor.sensor_type == SensorType.FLOW
        assert sensor.unit == "µL/min"

    def test_sensor_read(self):
        """Test taking a sensor reading."""
        sensor = Sensor(sensor_type=SensorType.PRESSURE)
        reading = sensor.read()

        assert reading.unit == "kPa"
        assert sensor.range_min <= reading.value <= sensor.range_max

    def test_sensor_calibrate(self):
        """Test sensor calibration."""
        sensor = Sensor(sensor_type=SensorType.TEMPERATURE)
        result = sensor.calibrate()

        assert "slope" in result
        assert "intercept" in result
        assert sensor.is_calibrated


class TestMicrofluidicChip:
    """Tests for MicrofluidicChip class."""

    def test_create_chip(self):
        """Test creating a microfluidic chip."""
        chip = MicrofluidicChip(name="test_chip")

        assert chip.name == "test_chip"
        assert len(chip.channels) == 0
        assert len(chip.pumps) == 0

    def test_add_components(self):
        """Test adding components to chip."""
        chip = MicrofluidicChip(name="test_chip")

        chip.add_channel(Channel(width=100, depth=50, length=1000))
        chip.add_pump(Pump(flow_rate=10))
        chip.add_valve(Valve())
        chip.add_sensor(Sensor(sensor_type=SensorType.FLOW))

        assert len(chip.channels) == 1
        assert len(chip.pumps) == 1
        assert len(chip.valves) == 1
        assert len(chip.sensors) == 1

    def test_chip_simulate(self):
        """Test running a simulation."""
        chip = MicrofluidicChip(name="test_chip")
        chip.add_channel(Channel(width=100, depth=50, length=1000))
        chip.add_pump(Pump(flow_rate=10))

        result = chip.simulate(duration=10, time_step=0.1)

        assert result.duration_seconds == 10
        assert result.num_time_steps > 0
        assert len(result.flow_rates) > 0

    def test_chip_start_stop_flow(self):
        """Test starting and stopping flow."""
        chip = MicrofluidicChip(name="test_chip")
        chip.add_pump(Pump(flow_rate=10))

        chip.start_flow()
        assert all(p.is_running for p in chip.pumps)

        chip.stop_flow()
        assert all(not p.is_running for p in chip.pumps)


class TestDropletGenerator:
    """Tests for DropletGenerator class."""

    def test_create_generator(self):
        """Test creating a droplet generator."""
        generator = DropletGenerator()

        assert not generator.is_running
        assert generator.droplet_count == 0

    def test_estimate_droplet_size(self):
        """Test droplet size estimation."""
        config = DropletGeneratorConfig(
            main_channel_width=100,
            continuous_flow_rate=5.0,
            dispersed_flow_rate=1.0,
        )
        generator = DropletGenerator(config=config)

        size = generator.estimate_droplet_size()
        assert size > 0
        assert size < 500  # Should be reasonable size

    def test_generate_droplet(self):
        """Test generating droplets."""
        generator = DropletGenerator()

        droplet = generator.generate_droplet(contents="water")

        assert droplet.volume > 0
        assert droplet.diameter > 0
        assert generator.droplet_count == 1

    def test_generate_batch(self):
        """Test batch generation."""
        generator = DropletGenerator()

        droplets = generator.generate_batch(count=10)

        assert len(droplets) == 10
        assert generator.droplet_count == 10


class TestDroplet:
    """Tests for Droplet class."""

    def test_create_from_diameter(self):
        """Test creating droplet from diameter."""
        droplet = Droplet.from_diameter(100)  # 100 µm diameter

        assert droplet.diameter == 100
        assert droplet.volume > 0

    def test_create_from_volume(self):
        """Test creating droplet from volume."""
        droplet = Droplet.from_volume(1.0)  # 1 pL

        assert droplet.volume == 1.0
        assert droplet.diameter > 0

    def test_droplet_surface_area(self):
        """Test surface area calculation."""
        droplet = Droplet.from_diameter(100)

        # Surface area of sphere: 4πr²
        expected = 4 * np.pi * (50) ** 2
        assert abs(droplet.surface_area - expected) < 0.01


class TestFlowSimulator:
    """Tests for FlowSimulator class."""

    def test_create_simulator(self):
        """Test creating a flow simulator."""
        network = ChannelNetwork([Channel(width=100, depth=50, length=1000)])
        simulator = FlowSimulator(network)

        assert simulator.network is network

    def test_run_simulation(self):
        """Test running simulation."""
        network = ChannelNetwork([Channel(width=100, depth=50, length=1000)])
        pump = Pump(flow_rate=10)
        simulator = FlowSimulator(network, pumps=[pump])

        result = simulator.run(duration=5, time_step=0.1)

        assert result.duration_seconds == 5
        assert len(result.flow_rates) > 0

    def test_calculate_residence_time(self):
        """Test residence time calculation."""
        channel = Channel(width=100, depth=50, length=1000)
        network = ChannelNetwork([channel])
        simulator = FlowSimulator(network)

        # At 10 µL/min, residence time depends on channel volume
        residence_time = simulator.calculate_residence_time(channel, 10.0)
        assert residence_time > 0
