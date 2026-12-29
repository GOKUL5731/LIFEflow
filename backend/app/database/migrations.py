from sqlalchemy import inspect, text

from app.database.session import engine


def run_sqlite_migrations() -> None:
    if engine.dialect.name != "sqlite":
        return
    inspector = inspect(engine)
    with engine.begin() as conn:
        if "users" in inspector.get_table_names():
            user_columns = {column["name"] for column in inspector.get_columns("users")}
            if "timezone" not in user_columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN timezone VARCHAR DEFAULT 'Asia/Calcutta'"))
            if "google_id" not in user_columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN google_id VARCHAR UNIQUE"))
            if "google_name" not in user_columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN google_name VARCHAR"))
            if "google_picture" not in user_columns:
                conn.execute(text("ALTER TABLE users ADD COLUMN google_picture VARCHAR"))

        if "storage_connections" in inspector.get_table_names():
            sc_columns = {column["name"] for column in inspector.get_columns("storage_connections")}
            if "service" not in sc_columns:
                conn.execute(text("ALTER TABLE storage_connections ADD COLUMN service VARCHAR DEFAULT 'default'"))
        if "reminders" in inspector.get_table_names():
            reminder_columns = {column["name"] for column in inspector.get_columns("reminders")}
            additions = {
                "event_id": "VARCHAR",
                "status": "VARCHAR DEFAULT 'SCHEDULED'",
                "failure_reason": "TEXT",
                "retryable": "BOOLEAN DEFAULT 0",
                "retry_count": "INTEGER DEFAULT 0",
                "dependency_type": "VARCHAR",
                "dependency_id": "VARCHAR",
                "offset_days": "INTEGER",
            }
            for name, ddl in additions.items():
                if name not in reminder_columns:
                    conn.execute(text(f"ALTER TABLE reminders ADD COLUMN {name} {ddl}"))
        if "documents" in inspector.get_table_names():
            document_columns = {column["name"] for column in inspector.get_columns("documents")}
            additions = {
                "storage_mode": "VARCHAR DEFAULT 'LOCAL_ONLY'",
                "local_path": "VARCHAR",
                "cloud_provider": "VARCHAR",
                "cloud_file_id": "VARCHAR",
                "cloud_folder_id": "VARCHAR",
                "encrypted": "BOOLEAN DEFAULT 0",
                "encryption_version": "VARCHAR",
                "sync_status": "VARCHAR DEFAULT 'LOCAL_ONLY'",
                "last_synced_at": "DATETIME",
                "remote_hash": "VARCHAR",
                "version": "INTEGER DEFAULT 1",
            }
            for name, ddl in additions.items():
                if name not in document_columns:
                    conn.execute(text(f"ALTER TABLE documents ADD COLUMN {name} {ddl}"))

        if "obligations" in inspector.get_table_names():
            obs_columns = {column["name"] for column in inspector.get_columns("obligations")}
            obs_additions = {
                "title": "VARCHAR DEFAULT 'Untitled'",
                "type": "VARCHAR DEFAULT 'OTHER'",
                "status": "VARCHAR DEFAULT 'PENDING'",
                "confidence": "FLOAT DEFAULT 1.0",
                "required_evidence_json": "JSON",
                "completed_at": "DATETIME",
                "completion_method": "VARCHAR",
            }
            for name, ddl in obs_additions.items():
                if name not in obs_columns:
                    conn.execute(text(f"ALTER TABLE obligations ADD COLUMN {name} {ddl}"))

        if "requirements" in inspector.get_table_names():
            req_columns = {column["name"] for column in inspector.get_columns("requirements")}
            req_additions = {
                "title": "VARCHAR DEFAULT 'Untitled'",
                "status": "VARCHAR DEFAULT 'PENDING'",
                "required": "BOOLEAN DEFAULT 1",
                "weight": "FLOAT DEFAULT 1.0",
                "obligation_id": "VARCHAR",
                "workflow_step_id": "VARCHAR",
            }
            for name, ddl in req_additions.items():
                if name not in req_columns:
                    conn.execute(text(f"ALTER TABLE requirements ADD COLUMN {name} {ddl}"))

        if "evidence" in inspector.get_table_names():
            ev_columns = {column["name"] for column in inspector.get_columns("evidence")}
            ev_additions = {
                "source_object_type": "VARCHAR",
                "source_object_id": "VARCHAR",
                "content_reference": "VARCHAR",
                "hash": "VARCHAR",
                "metadata_json": "JSON",
            }
            for name, ddl in ev_additions.items():
                if name not in ev_columns:
                    conn.execute(text(f"ALTER TABLE evidence ADD COLUMN {name} {ddl}"))

        # V1.4 Finance & Asset Intelligence migrations
        if "expenses" in inspector.get_table_names():
            exp_columns = {column["name"] for column in inspector.get_columns("expenses")}
            exp_additions = {
                "invoice_number": "VARCHAR",
                "payment_reference": "VARCHAR",
                "expense_type": "VARCHAR DEFAULT 'ONE_TIME'",
                "linked_warranty_id": "VARCHAR",
                "linked_bill_id": "VARCHAR",
                "document_id": "VARCHAR",
                "subtotal": "FLOAT",
                "tax": "FLOAT",
                "discount": "FLOAT",
                "items_json": "JSON",
                "is_duplicate": "BOOLEAN DEFAULT 0",
                "duplicate_of_id": "VARCHAR",
                "processing_method": "VARCHAR DEFAULT 'manual'",
                "processing_version": "VARCHAR DEFAULT 'v1.4'",
            }
            for name, ddl in exp_additions.items():
                if name not in exp_columns:
                    conn.execute(text(f"ALTER TABLE expenses ADD COLUMN {name} {ddl}"))

        if "assets" in inspector.get_table_names():
            asset_columns = {column["name"] for column in inspector.get_columns("assets")}
            asset_additions = {
                "category": "VARCHAR",
                "product_name": "VARCHAR",
                "condition": "VARCHAR DEFAULT 'NEW'",
                "location": "VARCHAR",
                "color": "VARCHAR",
                "specifications_json": "JSON",
                "source_id": "VARCHAR",
                "document_id": "VARCHAR",
                "confidence": "FLOAT DEFAULT 0.0",
                "processing_method": "VARCHAR DEFAULT 'manual'",
                "processing_version": "VARCHAR DEFAULT 'v1.4'",
                "purchase_memo": "TEXT",
            }
            for name, ddl in asset_additions.items():
                if name not in asset_columns:
                    conn.execute(text(f"ALTER TABLE assets ADD COLUMN {name} {ddl}"))

        if "warranties" in inspector.get_table_names():
            warranty_columns = {column["name"] for column in inspector.get_columns("warranties")}
            warranty_additions = {
                "status": "VARCHAR DEFAULT 'NOT_STARTED'",
                "serial_number": "VARCHAR",
                "terms": "TEXT",
                "document_id": "VARCHAR",
                "derived_from": "VARCHAR",
                "claim_history_json": "JSON",
                "reminder_days": "INTEGER DEFAULT 30",
                "processing_method": "VARCHAR DEFAULT 'manual'",
                "processing_version": "VARCHAR DEFAULT 'v1.4'",
            }
            for name, ddl in warranty_additions.items():
                if name not in warranty_columns:
                    conn.execute(text(f"ALTER TABLE warranties ADD COLUMN {name} {ddl}"))

        # Create new tables for V1.4
        new_tables = {
            "repairs": """
                CREATE TABLE IF NOT EXISTS repairs (
                    id VARCHAR PRIMARY KEY,
                    owner_id VARCHAR NOT NULL,
                    asset_id VARCHAR NOT NULL,
                    date DATETIME,
                    service_provider VARCHAR,
                    description TEXT DEFAULT '',
                    cost FLOAT,
                    warranty_claim BOOLEAN DEFAULT 0,
                    status VARCHAR DEFAULT 'SCHEDULED',
                    source_id VARCHAR,
                    document_id VARCHAR,
                    linked_expense_id VARCHAR,
                    service_type VARCHAR DEFAULT 'REPAIR',
                    confidence FLOAT DEFAULT 0.0,
                    processing_method VARCHAR DEFAULT 'manual',
                    processing_version VARCHAR DEFAULT 'v1.4',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (owner_id) REFERENCES users(id),
                    FOREIGN KEY (asset_id) REFERENCES assets(id),
                    FOREIGN KEY (source_id) REFERENCES sources(id),
                    FOREIGN KEY (document_id) REFERENCES documents(id)
                )
            """,
            "bills": """
                CREATE TABLE IF NOT EXISTS bills (
                    id VARCHAR PRIMARY KEY,
                    owner_id VARCHAR NOT NULL,
                    provider VARCHAR NOT NULL,
                    bill_number VARCHAR,
                    amount FLOAT NOT NULL,
                    currency VARCHAR DEFAULT 'INR',
                    due_date DATETIME,
                    billing_period_start DATETIME,
                    billing_period_end DATETIME,
                    status VARCHAR DEFAULT 'PENDING',
                    source_id VARCHAR,
                    document_id VARCHAR,
                    linked_expense_id VARCHAR,
                    payment_match_confidence FLOAT DEFAULT 0.0,
                    confidence FLOAT DEFAULT 0.0,
                    category VARCHAR,
                    processing_method VARCHAR DEFAULT 'manual',
                    processing_version VARCHAR DEFAULT 'v1.4',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (owner_id) REFERENCES users(id),
                    FOREIGN KEY (source_id) REFERENCES sources(id),
                    FOREIGN KEY (document_id) REFERENCES documents(id)
                )
            """,
            "subscriptions": """
                CREATE TABLE IF NOT EXISTS subscriptions (
                    id VARCHAR PRIMARY KEY,
                    owner_id VARCHAR NOT NULL,
                    provider VARCHAR NOT NULL,
                    amount FLOAT NOT NULL,
                    currency VARCHAR DEFAULT 'INR',
                    frequency VARCHAR NOT NULL,
                    next_expected_date DATETIME,
                    status VARCHAR DEFAULT 'ACTIVE',
                    source_id VARCHAR,
                    service_name VARCHAR,
                    category VARCHAR,
                    annualized_cost FLOAT,
                    linked_expense_ids JSON,
                    confidence FLOAT DEFAULT 0.0,
                    processing_method VARCHAR DEFAULT 'manual',
                    processing_version VARCHAR DEFAULT 'v1.4',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (owner_id) REFERENCES users(id),
                    FOREIGN KEY (source_id) REFERENCES sources(id)
                )
            """,
            "return_windows": """
                CREATE TABLE IF NOT EXISTS return_windows (
                    id VARCHAR PRIMARY KEY,
                    owner_id VARCHAR NOT NULL,
                    asset_id VARCHAR NOT NULL,
                    expense_id VARCHAR,
                    return_start DATETIME,
                    return_end DATETIME,
                    status VARCHAR DEFAULT 'RETURN_AVAILABLE',
                    policy_reference VARCHAR,
                    source_id VARCHAR,
                    document_id VARCHAR,
                    confidence FLOAT DEFAULT 0.0,
                    processing_method VARCHAR DEFAULT 'manual',
                    processing_version VARCHAR DEFAULT 'v1.4',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (owner_id) REFERENCES users(id),
                    FOREIGN KEY (asset_id) REFERENCES assets(id),
                    FOREIGN KEY (expense_id) REFERENCES expenses(id),
                    FOREIGN KEY (source_id) REFERENCES sources(id),
                    FOREIGN KEY (document_id) REFERENCES documents(id)
                )
            """,
        }

        for table_name, create_sql in new_tables.items():
            if table_name not in inspector.get_table_names():
                conn.execute(text(create_sql))

        # V1.5 Life Import & Timeline migrations
        if "life_import_jobs" not in inspector.get_table_names():
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS life_import_jobs (
                    id VARCHAR PRIMARY KEY,
                    owner_id VARCHAR NOT NULL,
                    status VARCHAR DEFAULT 'PENDING',
                    sources_json JSON,
                    started_at DATETIME,
                    completed_at DATETIME,
                    progress FLOAT DEFAULT 0.0,
                    items_found INTEGER DEFAULT 0,
                    items_processed INTEGER DEFAULT 0,
                    errors_json JSON,
                    created_records_json JSON,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (owner_id) REFERENCES users(id)
                )
            """))

        # Fix share_links table to match simple model
        if "share_links" in inspector.get_table_names():
            sl_columns = {column["name"] for column in inspector.get_columns("share_links")}
            if len(sl_columns) > 3:  # If it has extra columns
                conn.execute(text("DROP TABLE share_links"))
                conn.execute(text("""
                    CREATE TABLE share_links (
                        id VARCHAR PRIMARY KEY,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """))

        # V1.6 Post-V1 Intelligence Upgrade migrations
        new_tables_v16 = {
            "predictive_obligation_profiles": """
                CREATE TABLE IF NOT EXISTS predictive_obligation_profiles (
                    id VARCHAR PRIMARY KEY,
                    owner_id VARCHAR NOT NULL,
                    obligation_type VARCHAR,
                    historical_completion_times JSON,
                    average_delay_hours FLOAT DEFAULT 0.0,
                    completion_variance FLOAT DEFAULT 0.0,
                    preferred_action_time VARCHAR,
                    preferred_channel VARCHAR,
                    confidence FLOAT DEFAULT 0.0,
                    sample_count INTEGER DEFAULT 0,
                    min_sample_threshold INTEGER DEFAULT 3,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (owner_id) REFERENCES users(id)
                )
            """,
            "shared_obligations": """
                CREATE TABLE IF NOT EXISTS shared_obligations (
                    id VARCHAR PRIMARY KEY,
                    owner_id VARCHAR NOT NULL,
                    title VARCHAR,
                    description TEXT,
                    amount FLOAT,
                    currency VARCHAR DEFAULT 'INR',
                    deadline DATETIME,
                    status VARCHAR DEFAULT 'PENDING',
                    share_code VARCHAR UNIQUE,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (owner_id) REFERENCES users(id)
                )
            """,
            "shared_obligation_participants": """
                CREATE TABLE IF NOT EXISTS shared_obligation_participants (
                    id VARCHAR PRIMARY KEY,
                    obligation_id VARCHAR NOT NULL,
                    user_reference VARCHAR,
                    role VARCHAR DEFAULT 'PARTICIPANT',
                    contribution FLOAT,
                    status VARCHAR DEFAULT 'PENDING',
                    permissions_json JSON,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (obligation_id) REFERENCES shared_obligations(id)
                )
            """,
            "action_permissions": """
                CREATE TABLE IF NOT EXISTS action_permissions (
                    id VARCHAR PRIMARY KEY,
                    owner_id VARCHAR UNIQUE NOT NULL,
                    document_organization VARCHAR DEFAULT 'SAFE_AUTOMATION',
                    reminder_creation VARCHAR DEFAULT 'SAFE_AUTOMATION',
                    pdf_generation VARCHAR DEFAULT 'SAFE_AUTOMATION',
                    draft_messages VARCHAR DEFAULT 'SAFE_AUTOMATION',
                    send_messages VARCHAR DEFAULT 'CONFIRM_BEFORE_EXECUTION',
                    share_documents VARCHAR DEFAULT 'CONFIRM_BEFORE_EXECUTION',
                    submit_forms VARCHAR DEFAULT 'NEVER_AUTOMATE',
                    payments VARCHAR DEFAULT 'NEVER_AUTOMATE',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (owner_id) REFERENCES users(id)
                )
            """,
            "user_settings": """
                CREATE TABLE IF NOT EXISTS user_settings (
                    id VARCHAR PRIMARY KEY,
                    owner_id VARCHAR UNIQUE NOT NULL,
                    privacy_mode VARCHAR DEFAULT 'HYBRID',
                    ambient_voice_enabled BOOLEAN DEFAULT 0,
                    ambient_voice_auto_save BOOLEAN DEFAULT 0,
                    min_prediction_samples INTEGER DEFAULT 3,
                    confidence_threshold_high FLOAT DEFAULT 0.85,
                    confidence_threshold_medium FLOAT DEFAULT 0.60,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (owner_id) REFERENCES users(id)
                )
            """,
            "obligation_templates": """
                CREATE TABLE IF NOT EXISTS obligation_templates (
                    id VARCHAR PRIMARY KEY,
                    owner_id VARCHAR,
                    name VARCHAR,
                    description TEXT,
                    category VARCHAR DEFAULT 'CUSTOM',
                    is_public BOOLEAN DEFAULT 0,
                    usage_count INTEGER DEFAULT 0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (owner_id) REFERENCES users(id)
                )
            """,
            "template_steps": """
                CREATE TABLE IF NOT EXISTS template_steps (
                    id VARCHAR PRIMARY KEY,
                    template_id VARCHAR NOT NULL,
                    step_number INTEGER,
                    title VARCHAR,
                    description TEXT,
                    estimated_duration_hours FLOAT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (template_id) REFERENCES obligation_templates(id)
                )
            """,
            "template_requirements": """
                CREATE TABLE IF NOT EXISTS template_requirements (
                    id VARCHAR PRIMARY KEY,
                    template_id VARCHAR NOT NULL,
                    title VARCHAR,
                    required BOOLEAN DEFAULT 1,
                    weight FLOAT DEFAULT 1.0,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (template_id) REFERENCES obligation_templates(id)
                )
            """,
            "template_evidence_rules": """
                CREATE TABLE IF NOT EXISTS template_evidence_rules (
                    id VARCHAR PRIMARY KEY,
                    template_id VARCHAR NOT NULL,
                    evidence_type VARCHAR,
                    required BOOLEAN DEFAULT 1,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (template_id) REFERENCES obligation_templates(id)
                )
            """,
            "template_reminder_rules": """
                CREATE TABLE IF NOT EXISTS template_reminder_rules (
                    id VARCHAR PRIMARY KEY,
                    template_id VARCHAR NOT NULL,
                    days_before_deadline INTEGER,
                    message_template VARCHAR,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (template_id) REFERENCES obligation_templates(id)
                )
            """,
        }

        for table_name, create_sql in new_tables_v16.items():
            if table_name not in inspector.get_table_names():
                conn.execute(text(create_sql))

        # Add multimodal columns to evidence_matches if they don't exist
        if "evidence_matches" in inspector.get_table_names():
            em_columns = {column["name"] for column in inspector.get_columns("evidence_matches")}
            em_additions = {
                "visual_similarity": "FLOAT DEFAULT 0.0",
                "text_similarity": "FLOAT DEFAULT 0.0",
                "metadata_similarity": "FLOAT DEFAULT 0.0",
                "temporal_match": "BOOLEAN DEFAULT 0",
                "graph_context_score": "FLOAT DEFAULT 0.0",
                "modality_weights_json": "JSON",
            }
            for name, ddl in em_additions.items():
                if name not in em_columns:
                    conn.execute(text(f"ALTER TABLE evidence_matches ADD COLUMN {name} {ddl}"))
