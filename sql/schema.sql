-- Generated from SQLAlchemy models (PostgreSQL dialect).
-- 应用启动时也会自动 create_all，本文件用于 DB 评审与手工建库。

CREATE TABLE app_settings (
	key VARCHAR(64) NOT NULL, 
	value JSONB NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (key)
);
CREATE TABLE conversations (
	id SERIAL NOT NULL, 
	home_id INTEGER NOT NULL, 
	user_id INTEGER, 
	title VARCHAR(128) NOT NULL, 
	context JSONB NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(home_id) REFERENCES homes (id) ON DELETE CASCADE, 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE TABLE conversation_messages (
	id SERIAL NOT NULL, 
	conversation_id INTEGER NOT NULL, 
	role VARCHAR(16) NOT NULL, 
	text TEXT NOT NULL, 
	payload JSONB NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(conversation_id) REFERENCES conversations (id) ON DELETE CASCADE
);
CREATE TABLE config_snapshots (
	id SERIAL NOT NULL, 
	label VARCHAR(128) NOT NULL, 
	kind VARCHAR(16) NOT NULL, 
	payload JSONB NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE audit_logs (
	id SERIAL NOT NULL, 
	actor VARCHAR(64) NOT NULL, 
	action VARCHAR(64) NOT NULL, 
	target VARCHAR(128) NOT NULL, 
	detail JSONB NOT NULL, 
	ts TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE furniture_types (
	id SERIAL NOT NULL, 
	key VARCHAR(64) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	category VARCHAR(32) NOT NULL, 
	sub_type VARCHAR(64) NOT NULL, 
	icon VARCHAR(32) NOT NULL, 
	width FLOAT NOT NULL, 
	height FLOAT NOT NULL, 
	depth FLOAT NOT NULL, 
	color VARCHAR(16) NOT NULL, 
	price FLOAT NOT NULL, 
	capabilities JSONB, 
	model JSONB, 
	sort_order INTEGER NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE users (
	id SERIAL NOT NULL, 
	username VARCHAR(64) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	display_name VARCHAR(64) NOT NULL, 
	role VARCHAR(32) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
CREATE TABLE homes (
	id SERIAL NOT NULL, 
	name VARCHAR(128) NOT NULL, 
	owner_id INTEGER, 
	area_m2 FLOAT, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner_id) REFERENCES users (id)
);
CREATE TABLE automation_rules (
	id SERIAL NOT NULL, 
	home_id INTEGER NOT NULL, 
	key VARCHAR(64) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	enabled BOOLEAN NOT NULL, 
	priority INTEGER NOT NULL, 
	condition JSONB NOT NULL, 
	actions JSONB NOT NULL, 
	cooldown_s INTEGER NOT NULL, 
	override_ttl_s INTEGER NOT NULL, 
	last_run_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_rule_home_key UNIQUE (home_id, key), 
	FOREIGN KEY(home_id) REFERENCES homes (id) ON DELETE CASCADE
);
CREATE TABLE automations (
	id SERIAL NOT NULL, 
	home_id INTEGER NOT NULL, 
	key VARCHAR(64) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	description VARCHAR(255) NOT NULL, 
	enabled BOOLEAN NOT NULL, 
	mode VARCHAR(16) NOT NULL, 
	max_runs INTEGER NOT NULL, 
	trigger JSONB NOT NULL, 
	conditions JSONB NOT NULL, 
	actions JSONB NOT NULL, 
	last_triggered TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_automation_home_key UNIQUE (home_id, key), 
	FOREIGN KEY(home_id) REFERENCES homes (id) ON DELETE CASCADE
);
CREATE TABLE floorplans (
	id SERIAL NOT NULL, 
	home_id INTEGER NOT NULL, 
	revision INTEGER NOT NULL, 
	data JSONB NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (home_id), 
	FOREIGN KEY(home_id) REFERENCES homes (id) ON DELETE CASCADE
);
CREATE TABLE rooms (
	id SERIAL NOT NULL, 
	home_id INTEGER NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	icon VARCHAR(32) NOT NULL, 
	sort_order INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_room_home_name UNIQUE (home_id, name), 
	FOREIGN KEY(home_id) REFERENCES homes (id) ON DELETE CASCADE
);
CREATE TABLE scenes (
	id SERIAL NOT NULL, 
	home_id INTEGER NOT NULL, 
	key VARCHAR(64) NOT NULL, 
	name VARCHAR(64) NOT NULL, 
	icon VARCHAR(32) NOT NULL, 
	description VARCHAR(255) NOT NULL, 
	enabled BOOLEAN NOT NULL, 
	priority INTEGER NOT NULL, 
	actions JSONB NOT NULL, 
	cooldown_s INTEGER NOT NULL, 
	last_run_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_scene_home_key UNIQUE (home_id, key), 
	FOREIGN KEY(home_id) REFERENCES homes (id) ON DELETE CASCADE
);
CREATE TABLE automation_runs (
	id SERIAL NOT NULL, 
	automation_id INTEGER NOT NULL, 
	trigger JSONB NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	trace JSONB NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(automation_id) REFERENCES automations (id) ON DELETE CASCADE
);
CREATE TABLE env_samples (
	id SERIAL NOT NULL, 
	home_id INTEGER NOT NULL, 
	room_id INTEGER, 
	temperature FLOAT, 
	humidity FLOAT, 
	illuminance FLOAT, 
	occupancy BOOLEAN, 
	outdoor_temp FLOAT, 
	ts TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(home_id) REFERENCES homes (id) ON DELETE CASCADE, 
	FOREIGN KEY(room_id) REFERENCES rooms (id)
);
CREATE TABLE furniture (
	id SERIAL NOT NULL, 
	home_id INTEGER NOT NULL, 
	object_id VARCHAR(64) NOT NULL, 
	room_id INTEGER, 
	type_key VARCHAR(64) NOT NULL, 
	name VARCHAR(128) NOT NULL, 
	x FLOAT NOT NULL, 
	y FLOAT NOT NULL, 
	rotation FLOAT NOT NULL, 
	width FLOAT NOT NULL, 
	height FLOAT NOT NULL, 
	depth FLOAT NOT NULL, 
	props JSONB NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_furniture_home_object UNIQUE (home_id, object_id), 
	FOREIGN KEY(home_id) REFERENCES homes (id) ON DELETE CASCADE, 
	FOREIGN KEY(room_id) REFERENCES rooms (id)
);
CREATE TABLE scene_runs (
	id SERIAL NOT NULL, 
	scene_id INTEGER NOT NULL, 
	request_id VARCHAR(64) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	trace JSONB NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(scene_id) REFERENCES scenes (id) ON DELETE CASCADE
);
CREATE TABLE devices (
	id SERIAL NOT NULL, 
	home_id INTEGER NOT NULL, 
	room_id INTEGER, 
	furniture_id INTEGER, 
	object_id VARCHAR(64), 
	type_key VARCHAR(64) NOT NULL, 
	name VARCHAR(128) NOT NULL, 
	online BOOLEAN NOT NULL, 
	state JSONB NOT NULL, 
	reported_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_device_home_object UNIQUE (home_id, object_id), 
	FOREIGN KEY(home_id) REFERENCES homes (id) ON DELETE CASCADE, 
	FOREIGN KEY(room_id) REFERENCES rooms (id), 
	FOREIGN KEY(furniture_id) REFERENCES furniture (id) ON DELETE SET NULL
);
CREATE TABLE commands (
	id SERIAL NOT NULL, 
	device_id INTEGER NOT NULL, 
	request_id VARCHAR(64) NOT NULL, 
	capability VARCHAR(64) NOT NULL, 
	value JSONB NOT NULL, 
	payload JSONB NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	retries INTEGER NOT NULL, 
	error TEXT, 
	issued_by VARCHAR(64) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(device_id) REFERENCES devices (id) ON DELETE CASCADE
);
CREATE TABLE device_overrides (
	id SERIAL NOT NULL, 
	device_id INTEGER NOT NULL, 
	until TIMESTAMP WITH TIME ZONE NOT NULL, 
	by_user VARCHAR(64) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(device_id) REFERENCES devices (id) ON DELETE CASCADE
);
CREATE TABLE device_state_logs (
	id SERIAL NOT NULL, 
	device_id INTEGER NOT NULL, 
	capability VARCHAR(64) NOT NULL, 
	value JSONB NOT NULL, 
	source VARCHAR(32) NOT NULL, 
	request_id VARCHAR(64), 
	ts TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(device_id) REFERENCES devices (id) ON DELETE CASCADE
);
CREATE TABLE entities (
	id SERIAL NOT NULL, 
	device_id INTEGER NOT NULL, 
	entity_id VARCHAR(128) NOT NULL, 
	unique_id VARCHAR(160) NOT NULL, 
	name VARCHAR(128) NOT NULL, 
	domain VARCHAR(32) NOT NULL, 
	key VARCHAR(64) NOT NULL, 
	state VARCHAR(255) NOT NULL, 
	attributes JSONB NOT NULL, 
	unit VARCHAR(32), 
	device_class VARCHAR(64), 
	state_class VARCHAR(64), 
	available BOOLEAN NOT NULL, 
	last_changed TIMESTAMP WITH TIME ZONE NOT NULL, 
	last_reported TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_entity_device_key UNIQUE (device_id, key), 
	FOREIGN KEY(device_id) REFERENCES devices (id) ON DELETE CASCADE
);
CREATE TABLE entity_state_logs (
	id SERIAL NOT NULL, 
	entity_pk INTEGER NOT NULL, 
	entity_id VARCHAR(128) NOT NULL, 
	state VARCHAR(255) NOT NULL, 
	attributes JSONB NOT NULL, 
	source VARCHAR(32) NOT NULL, 
	ts TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(entity_pk) REFERENCES entities (id) ON DELETE CASCADE
);

CREATE INDEX ix_conversations_home_id ON conversations (home_id);
CREATE INDEX ix_conversations_user_id ON conversations (user_id);
CREATE INDEX ix_conversation_messages_conversation_id ON conversation_messages (conversation_id);
CREATE INDEX ix_conversation_messages_created_at ON conversation_messages (created_at);
CREATE INDEX ix_config_snapshots_created_at ON config_snapshots (created_at);
CREATE INDEX ix_audit_logs_action ON audit_logs (action);
CREATE INDEX ix_audit_logs_ts ON audit_logs (ts);
CREATE UNIQUE INDEX ix_furniture_types_key ON furniture_types (key);
CREATE INDEX ix_furniture_types_category ON furniture_types (category);
CREATE UNIQUE INDEX ix_users_username ON users (username);
CREATE INDEX ix_automation_rules_home_id ON automation_rules (home_id);
CREATE INDEX ix_automation_rules_key ON automation_rules (key);
CREATE INDEX ix_automations_home_id ON automations (home_id);
CREATE INDEX ix_automations_key ON automations (key);
CREATE INDEX ix_rooms_home_id ON rooms (home_id);
CREATE INDEX ix_scenes_home_id ON scenes (home_id);
CREATE INDEX ix_scenes_key ON scenes (key);
CREATE INDEX ix_automation_runs_automation_id ON automation_runs (automation_id);
CREATE INDEX ix_env_samples_room_id ON env_samples (room_id);
CREATE INDEX ix_env_samples_home_id ON env_samples (home_id);
CREATE INDEX ix_env_samples_ts ON env_samples (ts);
CREATE INDEX ix_furniture_home_type ON furniture (home_id, type_key);
CREATE INDEX ix_furniture_type_key ON furniture (type_key);
CREATE INDEX ix_furniture_room_id ON furniture (room_id);
CREATE INDEX ix_furniture_home_id ON furniture (home_id);
CREATE INDEX ix_furniture_object_id ON furniture (object_id);
CREATE UNIQUE INDEX ix_scene_runs_request_id ON scene_runs (request_id);
CREATE INDEX ix_scene_runs_scene_id ON scene_runs (scene_id);
CREATE INDEX ix_devices_type_key ON devices (type_key);
CREATE INDEX ix_devices_furniture_id ON devices (furniture_id);
CREATE INDEX ix_devices_object_id ON devices (object_id);
CREATE INDEX ix_devices_home_id ON devices (home_id);
CREATE INDEX ix_devices_room_id ON devices (room_id);
CREATE INDEX ix_commands_device_id ON commands (device_id);
CREATE UNIQUE INDEX ix_commands_request_id ON commands (request_id);
CREATE UNIQUE INDEX ix_device_overrides_device_id ON device_overrides (device_id);
CREATE INDEX ix_device_state_logs_device_id ON device_state_logs (device_id);
CREATE INDEX ix_device_state_logs_ts ON device_state_logs (ts);
CREATE INDEX ix_device_state_logs_request_id ON device_state_logs (request_id);
CREATE INDEX ix_entities_device_id ON entities (device_id);
CREATE UNIQUE INDEX ix_entities_entity_id ON entities (entity_id);
CREATE INDEX ix_entities_domain ON entities (domain);
CREATE UNIQUE INDEX ix_entities_unique_id ON entities (unique_id);
CREATE INDEX ix_entity_state_logs_ts ON entity_state_logs (ts);
CREATE INDEX ix_entity_state_logs_entity_pk ON entity_state_logs (entity_pk);
CREATE INDEX ix_entity_state_logs_entity_id ON entity_state_logs (entity_id);
