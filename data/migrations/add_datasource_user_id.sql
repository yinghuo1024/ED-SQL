-- 为已有 datasource 表增加 user_id 列（多租户绑定）
-- 在已存在的数据源库上执行此脚本即可，新库可直接使用 data_agent.sql

SET NAMES utf8mb4;

-- 若列已存在可忽略报错
ALTER TABLE `datasource`
  ADD COLUMN `user_id` bigint NULL DEFAULT NULL COMMENT '所属用户ID（关联 user 表，多租户隔离）' AFTER `description`;

-- 为按用户筛选建索引（若已存在请忽略）
CREATE INDEX `idx_datasource_user_id` ON `datasource`(`user_id`);
