-- Any Bluetooth audio output becomes the default sink as soon as it connects, even one never
-- used before; WirePlumber's own history otherwise keeps the last chosen output (the laptop
-- speakers). Streams follow the default. When the device goes away WirePlumber falls back
-- to the next output in its history, so nothing is needed for disconnects.
SimpleEventHook {
  name = "custom/bt-autoswitch",
  interests = {
    EventInterest {
      Constraint { "event.type", "=", "node-added" },
      Constraint { "media.class", "=", "Audio/Sink" },
      Constraint { "node.name", "#", "bluez_output.*" },
    },
  },
  execute = function (event)
    local name = event:get_subject ().properties ["node.name"]
    local om = event:get_source ():call ("get-object-manager", "metadata")
    local metadata = om:lookup { Constraint { "metadata.name", "=", "default" } }
    if not metadata then return end
    Log.info ("bt-autoswitch: default sink -> " .. name)
    metadata:set (0, "default.configured.audio.sink", "Spa:String:JSON",
                  Json.Object { ["name"] = name }:to_string ())
  end
}:register ()
