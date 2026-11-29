CREATE TABLE favorites (
    user_id integer NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
    mask_id integer NOT NULL REFERENCES masks(id) ON DELETE CASCADE,
    PRIMARY KEY (user_id, mask_id)
);