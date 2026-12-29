CREATE TABLE totals (
    post TEXT PRIMARY KEY,
    views INTEGER NOT NULL DEFAULT 0 CHECK (views >= 0),
    likes INTEGER NOT NULL DEFAULT 0 CHECK (likes >= 0)
);

CREATE TABLE daily_reads (
    day TEXT NOT NULL,
    post TEXT NOT NULL,
    visitor TEXT NOT NULL,
    PRIMARY KEY (day, post, visitor)
);

CREATE TABLE likes (
    post TEXT NOT NULL,
    visitor TEXT NOT NULL,
    PRIMARY KEY (post, visitor)
);

-- Only a new, unique row fires the trigger. A retry cannot increment the total.
CREATE TRIGGER count_read AFTER INSERT ON daily_reads BEGIN
    INSERT INTO totals (post, views) VALUES (NEW.post, 1)
    ON CONFLICT(post) DO UPDATE SET views = views + 1;

    -- Bound cleanup work when the first visitor arrives after midnight.
    DELETE FROM daily_reads WHERE rowid IN (
        SELECT rowid FROM daily_reads WHERE day < NEW.day LIMIT 64
    );
END;

CREATE TRIGGER count_like AFTER INSERT ON likes BEGIN
    INSERT INTO totals (post, likes) VALUES (NEW.post, 1)
    ON CONFLICT(post) DO UPDATE SET likes = likes + 1;
END;

CREATE TRIGGER remove_like AFTER DELETE ON likes BEGIN
    UPDATE totals SET likes = likes - 1 WHERE post = OLD.post;
END;
