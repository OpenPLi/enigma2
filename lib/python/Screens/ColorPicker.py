from Components.ActionMap import HelpableNumberActionMap
from Components.ConfigList import ConfigListScreen
from Components.Label import Label
from Components.ProgressBar import ProgressBar
from Components.Sources.StaticText import StaticText
from Components.config import ConfigSlider
from Screens.HelpMenu import HelpableScreen
from Screens.Screen import Screen
from enigma import eTimer, gRGB


class ColorPicker(Screen, ConfigListScreen, HelpableScreen):
	"""Select an RGB color with the remote control; return #RRGGBB or None."""

	skin = """
	<screen name="ColorPicker" position="center,center" size="540,350" title="Color adjustment">
		<widget name="config" position="20,20" size="500,120" itemHeight="40" scrollbarMode="showNever" />
		<widget name="bar_red" position="120,30" size="385,20" zPosition="1" foregroundColor="#FF0000" backgroundColor="#303030" borderWidth="1" borderColor="#B0B0B0" />
		<widget name="bar_green" position="120,70" size="385,20" zPosition="1" foregroundColor="#00FF00" backgroundColor="#303030" borderWidth="1" borderColor="#B0B0B0" />
		<widget name="bar_blue" position="120,110" size="385,20" zPosition="1" foregroundColor="#0000FF" backgroundColor="#303030" borderWidth="1" borderColor="#B0B0B0" />
		<widget name="preview" position="20,160" size="500,60" backgroundColor="#808080" transparent="0" />
		<widget name="hex" position="20,230" size="500,28" font="Regular;24" halign="center" valign="center" />
		<widget name="numberInput" position="200,168" size="140,44" zPosition="2" font="Regular;26" halign="center" valign="center" foregroundColor="#FFFFFF" backgroundColor="#303030" borderColor="#B0B0B0" borderWidth="1" />
		<widget name="sample" position="20,260" size="500,28" font="Regular;26" halign="center" valign="center" />
		<widget source="key_red" render="Label" position="100,305" size="160,30" font="Regular;20" backgroundColor="#9f1313" halign="center" valign="center" />
		<widget source="key_green" render="Label" position="280,305" size="160,30" font="Regular;20" backgroundColor="#176517" halign="center" valign="center" />
	</screen>"""

	def __init__(self, session, color="#808080", step=8):
		Screen.__init__(self, session)
		HelpableScreen.__init__(self)
		if not isinstance(step, int) or not 1 <= step <= 16:
			step = 8
		self.steps = sorted({1, 8, 16, step})
		self.setTitle(_("Color adjustment (step %d)") % step)
		try:
			rgb = int(color.lstrip("#"), 16) & 0xFFFFFF
		except (AttributeError, TypeError, ValueError):
			rgb = 0x808080

		self.numberInputLimit = 2000

		self.red = ConfigSlider(default=(rgb >> 16) & 0xFF, increment=step, limits=(0, 255))
		self.green = ConfigSlider(default=(rgb >> 8) & 0xFF, increment=step, limits=(0, 255))
		self.blue = ConfigSlider(default=rgb & 0xFF, increment=step, limits=(0, 255))

		self["bar_red"] = ProgressBar()
		self["bar_green"] = ProgressBar()
		self["bar_blue"] = ProgressBar()

		self["preview"] = Label("")
		self["hex"] = Label("")
		self["sample"] = Label("")

		self["key_red"] = StaticText(_("Cancel"))
		self["key_green"] = StaticText(_("OK"))

		self["numberInput"] = Label("")
		self["numberInput"].hide()

		ConfigListScreen.__init__(self, [
			("R", self.red),
			("G", self.green),
			("B", self.blue),
		], session=session, on_change=self.updatePreview)

		self["config"].l.setSeperation(100)
		self["config"].l.setSlider(0, 0)

		self.numberBuffer = ""
		self.numberTimer = eTimer()
		self.numberTimer.callback.append(self.resetNumberInput)
		self.onClose.append(self.numberTimer.stop)
		self["config"].onSelectionChanged.append(self.resetNumberInput)
		actions = {
			"ok": (self.accept, _("Confirm selected color")),
			"cancel": (self.cancel, _("Cancel color selection")),
			"red": (self.cancel, _("Cancel color selection")),
			"green": (self.accept, _("Confirm selected color")),
			"left": (self.keyLeft, _("Decrease selected RGB component by the current step")),
			"right": (self.keyRight, _("Increase selected RGB component by the current step")),
			"pageUp": (lambda: self.changeStep(1), _("Increase adjustment step (%s)") % ", ".join(map(str, self.steps))),
			"pageDown": (lambda: self.changeStep(-1), _("Decrease adjustment step (%s)") % ", ".join(map(str, reversed(self.steps)))),
		}
		numberHelp = _("Enter RGB component (0-255), limit for digit: %ss") % ("%g" % (self.numberInputLimit / 1000))
		actions.update({str(i): (self.enterDigit, numberHelp) for i in range(10)})
		self["actions"] = HelpableNumberActionMap(
			self, ["OkCancelActions", "NavigationActions", "NumberActions", "ColorActions"], actions, -2)
		# hide the default ConfigListScreen help entries:
		self.helpList[:] = [entry for entry in self.helpList if entry[0] is self["actions"]]

		self.onLayoutFinish.append(self.initBars)

	def setIncrement(self, increment):
		self.resetNumberInput()
		for channel in (self.red, self.green, self.blue):
			channel.increment = increment
		self.setTitle(_("Color adjustment (step %d)") % increment)

	def changeStep(self, direction):
		self.setIncrement(self.steps[(self.steps.index(self.red.increment) + direction) % len(self.steps)])

	def resetNumberInput(self):
		self.numberTimer.stop()
		self.numberBuffer = ""
		self["numberInput"].hide()

	def enterDigit(self, digit):
		digits = self.numberBuffer + str(digit)
		if int(digits) > 255:
			digits = str(digit)
		self.numberBuffer = digits
		self.numberTimer.stop()
		if len(digits) == 3:
			self.numberBuffer = ""
		self.numberTimer.start(self.numberInputLimit, True)
		entry = self["config"].getCurrent()
		if entry:
			entry[1].value = int(digits)
			self["config"].invalidateCurrent()
			self.updatePreview()
			self["numberInput"].setText("%s: %s" % (entry[0], digits))
			self["numberInput"].show()

	def keyLeft(self):
		self.resetNumberInput()
		ConfigListScreen.keyLeft(self)

	def keyRight(self):
		self.resetNumberInput()
		ConfigListScreen.keyRight(self)

	def initBars(self):
		for channel in ("red", "green", "blue"):
			self["bar_" + channel].range = (0, 255)
		self.updatePreview()

	def getColor(self):
		return "#%02X%02X%02X" % (self.red.value, self.green.value, self.blue.value)

	def updatePreview(self):
		for channel, value, shift in (("red", self.red.value, 16),
				("green", self.green.value, 8), ("blue", self.blue.value, 0)):
			bar = self["bar_" + channel]
			bar.value = value
			if bar.instance is not None:
				bar.instance.setForegroundColor(gRGB(value << shift))
		color = self.getColor()
		self["hex"].setText(color)
		self["sample"].setText(_("Normal text") + "  |  " + (r"\c%08X%s\C" % (int(color[1:], 16), _("Colored text"))))
		if self["preview"].instance is not None:
			self["preview"].instance.setBackgroundColor(gRGB(int(color[1:], 16)))
			self["preview"].instance.invalidate()

	def accept(self):
		self.close(self.getColor())

	def cancel(self):
		self.close(None)
