-- OBBY SCANNER: показывает устройство твоей игры, чтобы его можно было скопировать.
-- Только Roblox Studio, во время Play, через Command Bar (View -> Command Bar).
--   1) Переключись на Server, запусти скрипт (сохранит серверную часть).
--   2) Переключись на Client, запусти ещё раз (появится меню).
-- Ничего в игре не меняет: после Stop всё временное исчезает.

local PART_SIZE = 15000 -- символов в одной части: TextBox плохо показывает больше ~16000
local MAX_LINES = 5000 -- предел строк на сервис
local MAX_DEPTH = 14
local MAX_GROUPS = 60 -- предел разных групп внутри одного объекта
local STORE_NAME = "__ObbyScannerServer"
local GUI_NAME = "__ObbyScannerGui"

local RunService = game:GetService("RunService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

if not RunService:IsStudio() then
	warn("[Scanner] Скрипт работает только в Roblox Studio.")
	return
end
if not RunService:IsRunning() then
	warn("[Scanner] Сначала нажми Play.")
	return
end

local isServer = RunService:IsServer()

local SKIP_CLASS = {
	Terrain = true, Camera = true, Weld = true, WeldConstraint = true, Motor6D = true,
	TouchTransmitter = true, UICorner = true, UIStroke = true, UIPadding = true,
	UIGradient = true, UIAspectRatioConstraint = true, UISizeConstraint = true,
	UITextSizeConstraint = true, UIScale = true, PlayerGui = true, PlayerScripts = true,
	Keyframe = true, Pose = true,
}

local function round(n)
	return math.floor(n * 100 + 0.5) / 100
end

local function show(v)
	local t = typeof(v)
	if t == "Vector3" then
		return `{round(v.X)},{round(v.Y)},{round(v.Z)}`
	elseif t == "CFrame" then
		local x, y, z = v:ToOrientation()
		return `pos {show(v.Position)} rot {round(math.deg(x))},{round(math.deg(y))},{round(math.deg(z))}`
	elseif t == "number" then
		return tostring(round(v))
	elseif t == "Instance" then
		return v:GetFullName()
	end
	local s = string.gsub(tostring(v), "[\r\n]+", " ")
	if #s > 80 then
		s = string.sub(s, 1, utf8.offset(s, 0, 80) - 1) .. "…"
	end
	return s
end

local function describe(inst)
	local out = { `{inst.Name} [{inst.ClassName}]` }
	local function add(key, value)
		table.insert(out, `{key}={show(value)}`)
	end
	if inst:IsA("BasePart") then
		add("size", inst.Size)
		add("cf", inst.CFrame)
		add("mat", inst.Material.Name)
		add("anch", inst.Anchored)
		if not inst.CanCollide then add("collide", false) end
		if inst.Transparency > 0 then add("transp", inst.Transparency) end
	elseif inst:IsA("Model") then
		add("pivot", inst:GetPivot())
		if inst.PrimaryPart then add("primary", inst.PrimaryPart.Name) end
	elseif inst:IsA("ValueBase") then
		add("value", (inst :: any).Value)
	elseif inst:IsA("TextLabel") or inst:IsA("TextButton") then
		add("text", inst.Text)
	end
	for key, value in inst:GetAttributes() do
		add("@" .. key, value)
	end
	local tags = inst:GetTags()
	if #tags > 0 then add("tags", table.concat(tags, ",")) end
	return table.concat(out, " ")
end

local function shouldSkip(inst)
	return SKIP_CLASS[inst.ClassName]
		or inst.Name == STORE_NAME
		or inst.Name == GUI_NAME
		or (inst:IsA("Model") and Players:GetPlayerFromCharacter(inst) ~= nil)
end

-- Похожие соседи (Plot1, Plot2, ...) сворачиваются: показываем 2 самых наполненных.
local function dumpTree(root, lines)
	local limit = #lines + MAX_LINES
	local visited = 0

	local function walk(inst, depth)
		if #lines >= limit then return end
		visited += 1
		if visited % 500 == 0 then task.wait() end
		table.insert(lines, string.rep(" ", depth) .. describe(inst))

		local children = inst:GetChildren()
		if #children == 0 then return end
		if depth >= MAX_DEPTH then
			table.insert(lines, string.rep(" ", depth + 1) .. `… глубже ещё {#inst:GetDescendants()}`)
			return
		end

		local groups, order = {}, {}
		for _, child in children do
			if shouldSkip(child) then continue end
			local key = child.ClassName .. "|" .. string.gsub(child.Name, "%d+", "#")
			if not groups[key] then
				groups[key] = {}
				table.insert(order, key)
			end
			table.insert(groups[key], child)
		end

		for i, key in order do
			if i > MAX_GROUPS then
				table.insert(lines, string.rep(" ", depth + 1) .. `… ещё групп: {#order - MAX_GROUPS}`)
				break
			end
			local group = groups[key]
			local total = #group
			if total > 3 then
				local weight = {}
				for _, child in group do
					weight[child] = #child:GetDescendants()
				end
				table.sort(group, function(a, b)
					return weight[a] > weight[b]
				end)
				walk(group[1], depth + 1)
				walk(group[2], depth + 1)
				table.insert(lines, string.rep(" ", depth + 1) .. `… и ещё {total - 2} похожих на {group[1].Name}`)
			else
				for _, child in group do
					walk(child, depth + 1)
				end
			end
		end
	end

	walk(root, 0)
	if #lines >= limit then
		table.insert(lines, `!! {root.Name}: обрезано на {MAX_LINES} строках`)
	end
end

local function inCharacter(inst)
	local model = inst:FindFirstAncestorOfClass("Model")
	return model ~= nil and Players:GetPlayerFromCharacter(model) ~= nil
end

local function dumpSources(root, lines, seen)
	for _, inst in root:GetDescendants() do
		if not inst:IsA("LuaSourceContainer") or inCharacter(inst) then continue end
		local ok, source = pcall(function()
			return (inst :: any).Source
		end)
		table.insert(lines, `--=== {inst:GetFullName()} [{inst.ClassName}]`)
		if ok and seen[source] then
			table.insert(lines, `-- (тот же код, что в {seen[source]})`)
		elseif ok and source ~= "" then
			seen[source] = inst:GetFullName()
			for _, line in string.split(source, "\n") do
				table.insert(lines, (string.gsub(line, "\r", "")))
			end
		else
			table.insert(lines, "-- (код недоступен с этой стороны)")
		end
	end
end

local function collect(services)
	local tree, code, seen = {}, {}, {}
	for _, name in services do
		local ok, service = pcall(game.GetService, game, name)
		if not ok then continue end
		table.insert(tree, `\n##### {name}`)
		local done, err = pcall(dumpTree, service, tree)
		if not done then table.insert(tree, `!! ошибка: {err}`) end
		if name == "Players" then continue end -- там только копии из Starter-папок
		done, err = pcall(dumpSources, service, code, seen)
		if not done then table.insert(code, `-- !! ошибка: {err}`) end
	end
	return table.concat(tree, "\n"), table.concat(code, "\n")
end

-- Режет текст по границам строк, а слишком длинную строку по границам UTF-8 символов.
local function split(text, size)
	local parts, buffer, length = {}, {}, 0
	local function flush()
		if #buffer > 0 then
			table.insert(parts, table.concat(buffer, "\n"))
			buffer, length = {}, 0
		end
	end
	for _, line in string.split(text, "\n") do
		while #line > size do
			flush()
			local cut = size
			while cut > 1 do
				local nextByte = string.byte(line, cut + 1)
				if nextByte < 128 or nextByte >= 192 then break end
				cut -= 1
			end
			table.insert(parts, string.sub(line, 1, cut))
			line = string.sub(line, cut + 1)
		end
		if length + #line + 1 > size then flush() end
		table.insert(buffer, line)
		length += #line + 1
	end
	flush()
	return parts
end

---------------------------------------------------------------- SERVER
if isServer then
	local tree, code = collect({ "ServerScriptService", "ServerStorage" })
	local old = ReplicatedStorage:FindFirstChild(STORE_NAME)
	if old then old:Destroy() end
	local store = Instance.new("Folder")
	store.Name = STORE_NAME
	for kind, text in { Tree = tree, Code = code } do
		for i, chunk in split(text, 100000) do
			local value = Instance.new("StringValue")
			value.Name = kind .. i
			value.Value = chunk
			value.Parent = store
		end
	end
	store:SetAttribute("Tree", #split(tree, 100000))
	store:SetAttribute("Code", #split(code, 100000))
	store.Parent = ReplicatedStorage
	print("[Scanner] Серверная часть готова. Переключись на Client и запусти скрипт ещё раз.")
	return
end

---------------------------------------------------------------- CLIENT
local player = Players.LocalPlayer
local playerGui = player:WaitForChild("PlayerGui")
local oldGui = playerGui:FindFirstChild(GUI_NAME)
if oldGui then oldGui:Destroy() end

local function make(class, props, parent)
	local inst = Instance.new(class)
	for key, value in props do
		inst[key] = value
	end
	inst.Parent = parent
	return inst
end

local gui = make("ScreenGui", {
	Name = GUI_NAME, ResetOnSpawn = false, DisplayOrder = 10000,
}, playerGui)
local frame = make("Frame", {
	AnchorPoint = Vector2.new(0.5, 0.5), Position = UDim2.fromScale(0.5, 0.5),
	Size = UDim2.fromScale(0.6, 0.7), BackgroundColor3 = Color3.fromRGB(28, 30, 36),
	BorderSizePixel = 0, Active = true,
}, gui)
make("UICorner", { CornerRadius = UDim.new(0, 10) }, frame)

local status = make("TextLabel", {
	Position = UDim2.fromOffset(12, 6), Size = UDim2.new(1, -60, 0, 32),
	BackgroundTransparency = 1, TextColor3 = Color3.new(1, 1, 1), TextSize = 16,
	Font = Enum.Font.GothamMedium, TextXAlignment = Enum.TextXAlignment.Left,
	TextTruncate = Enum.TextTruncate.AtEnd, Text = "Сканирую…",
}, frame)

local function button(text, position, size, color)
	local b = make("TextButton", {
		Text = text, Position = position, Size = size, BackgroundColor3 = color,
		TextColor3 = Color3.new(1, 1, 1), TextSize = 16, Font = Enum.Font.GothamMedium,
		BorderSizePixel = 0,
	}, frame)
	make("UICorner", { CornerRadius = UDim.new(0, 6) }, b)
	return b
end

local GRAY = Color3.fromRGB(62, 66, 78)
local close = button("X", UDim2.new(1, -40, 0, 8), UDim2.fromOffset(30, 28), Color3.fromRGB(170, 60, 60))
local modeButton = button("", UDim2.new(0, 12, 1, -48), UDim2.new(0.3, -16, 0, 38), GRAY)
local prevButton = button("<", UDim2.new(0.3, 4, 1, -48), UDim2.new(0.12, -8, 0, 38), GRAY)
local nextButton = button(">", UDim2.new(0.42, 4, 1, -48), UDim2.new(0.12, -8, 0, 38), GRAY)
local copyButton = button("Скопировать", UDim2.new(0.54, 4, 1, -48), UDim2.new(0.46, -16, 0, 38), Color3.fromRGB(45, 130, 85))

local box = make("TextBox", {
	Position = UDim2.fromOffset(12, 44), Size = UDim2.new(1, -24, 1, -102),
	BackgroundColor3 = Color3.fromRGB(18, 19, 23), TextColor3 = Color3.fromRGB(215, 220, 230),
	BorderSizePixel = 0, ClearTextOnFocus = false, MultiLine = true, ClipsDescendants = true,
	TextXAlignment = Enum.TextXAlignment.Left, TextYAlignment = Enum.TextYAlignment.Top,
	Font = Enum.Font.Code, TextSize = 12, Text = "",
}, frame)

close.Activated:Connect(function()
	gui:Destroy()
end)

local tree, code = collect({
	"Workspace", "ReplicatedStorage", "ReplicatedFirst", "StarterGui",
	"StarterPlayer", "StarterPack", "Players", "Teams",
})

local store = ReplicatedStorage:FindFirstChild(STORE_NAME)
local function serverText(kind)
	if not store then
		return "\n!! Серверной части нет: сначала запусти скрипт в режиме Server"
	end
	local chunks = {}
	for i = 1, store:GetAttribute(kind) or 0 do
		local value = store:WaitForChild(kind .. i, 5)
		table.insert(chunks, if value then value.Value else "!! часть не загрузилась")
	end
	return "\n" .. table.concat(chunks, "\n")
end

local header = `PlaceId={game.PlaceId} Streaming={workspace.StreamingEnabled}`
local modes = {
	{ name = "Структура", parts = split(header .. tree .. serverText("Tree"), PART_SIZE) },
	{ name = "Код", parts = split(code .. serverText("Code"), PART_SIZE) },
}
local mode, page = 1, 1

local function render()
	local current = modes[mode]
	box.Text = `[{current.name} {page}/{#current.parts}]\n{current.parts[page]}`
	modeButton.Text = "Режим: " .. current.name
	status.Text = `{current.name}: часть {page} из {#current.parts}`
		.. (if store then "" else "  (без серверной части!)")
end

modeButton.Activated:Connect(function()
	mode = 3 - mode
	page = 1
	render()
end)
prevButton.Activated:Connect(function()
	page = math.max(1, page - 1)
	render()
end)
nextButton.Activated:Connect(function()
	page = math.min(#modes[mode].parts, page + 1)
	render()
end)
-- Roblox не даёт скриптам писать в буфер обмена, поэтому выделяем всё, а Ctrl+C жмёт человек.
copyButton.Activated:Connect(function()
	render()
	task.defer(function()
		box:CaptureFocus()
		task.wait()
		box.SelectionStart = 1
		box.CursorPosition = #box.Text + 1
		status.Text = `Выделено. Нажми Ctrl+C (часть {page} из {#modes[mode].parts})`
	end)
end)

render()
