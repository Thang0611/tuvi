-- Fresh DB or isolated restore target only. Run as the bootstrap administrator.
CREATE SCHEMA tuvi_crypto;
REVOKE ALL ON SCHEMA tuvi_crypto FROM PUBLIC;
CREATE EXTENSION pgcrypto WITH SCHEMA tuvi_crypto;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA tuvi_crypto FROM PUBLIC;
GRANT USAGE ON SCHEMA tuvi_crypto TO tuvi_migrator;
GRANT EXECUTE ON FUNCTION tuvi_crypto.pgp_sym_encrypt(text,text,text) TO tuvi_migrator;
GRANT EXECUTE ON FUNCTION tuvi_crypto.pgp_sym_decrypt(bytea,text) TO tuvi_migrator;
