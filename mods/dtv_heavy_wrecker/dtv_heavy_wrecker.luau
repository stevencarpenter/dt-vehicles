--!strict
-- The heavy wrecker's step script: two laws of its own for a driver on a gamepad, each written to a
-- [[value]] the road drive reads. step(dt) runs once a tick on the game that simulates the truck.
--
--   The service brake: the game's reverse assist brakes a truck that rolls forward while reverse is
--   held, and drives one that rolls backward while forward is held. Here forward held while the truck
--   backs also brakes it, at the pedal's depth, until it has all but stopped; the drive then takes it
--   forward. So either trigger held against the roll is the brake.
--
--   The steer: the stick asks a share of the lock the truck can take at its speed, the lock at which a
--   turn of its wheelbase's radius pulls tune.steer_accel across it. At a walk that is the whole lock;
--   the faster it goes the less a full stick turns the wheels, so a flick at speed does not put a tall
--   truck on its side.

local service = machine.value("service")
local wheel = machine.value("wheel")

function step(dt: number)
	local v = machine.forward_speed()
	local pedal = machine.lever("throttle")
	local brake = 0
	if pedal > 0 and v < 0 then
		brake = pedal * math.clamp((-v - tune.shuttle_from) / tune.shuttle_fade, 0, 1)
	end
	service:set(brake)

	local share = 1
	local speed = math.abs(v)
	if speed > 1 then
		local lock = math.atan(tune.steer_accel * tune.wheelbase / (speed * speed))
		share = math.min(1, lock / math.rad(tune.steer_lock_deg))
	end
	wheel:set(machine.lever("steer") * share)
end
