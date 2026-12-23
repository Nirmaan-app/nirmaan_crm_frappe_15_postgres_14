
import * as z from "zod";

/**
 * Regex for allowing only letters, numbers, spaces, dots (.), and @.
 */
// export const ALLOWED_NAME_CHARS_REGEX = /^[a-zA-Z0-9\s.@]+$/;
// export const ALLOWED_NAME_CHARS_REGEX = /^[a-zA-Z\u00C0-\u01FF\s\-\'\.]+$/;
export const ALLOWED_NAME_CHARS_REGEX = /^[A-Za-z0-9 _\-\.]+$/;




/**
 * Regex for input sanitization (removing invalid characters).
 * Replace matches of this regex with an empty string.
 */
// export const INVALID_NAME_CHARS_REGEX = /[^a-zA-Z0-9\s.@]/g;
// export const INVALID_NAME_CHARS_REGEX = /[/:?#%&]/;
export const INVALID_NAME_CHARS_REGEX = /[^A-Za-z0-9 _\-\.]/g; 




/**
 * Zod schema refinement for validating names.
 * - Checks allowed characters.
 * - explicitly disallows ".com" and ".in".
 */
export const nameValidationSchema = z.string()
    .min(1, "Name is required")
    .regex(ALLOWED_NAME_CHARS_REGEX, "Only letters, numbers, spaces, dots (.), and @ are allowed.")
    .refine(val => !/\.com/i.test(val) && !/\.in/i.test(val), "Domain extensions like .com and .in are not allowed.");

/**
 * A company's name, the one Sales use (`sales_reference_name`; company merge decision 17).
 *
 * Kept apart from `nameValidationSchema`, whose letters-digits-dots rule would refuse real company names such as
 * "L&L Consultants" or "Arka (Bangalore)". Here only control characters and < > are refused; spaces are tidied
 * (trimmed, runs collapsed) the way the server tidies them, and nothing is removed while typing.
 */
export const COMPANY_NAME_MIN_LENGTH = 2;
export const COMPANY_NAME_MAX_LENGTH = 140;
// eslint-disable-next-line no-control-regex -- control characters are exactly what this refuses
const REFUSED_COMPANY_NAME_CHARS_REGEX = /[\u0000-\u001F\u007F<>]/;

/** `"  Arka   Turnkey "` → `"Arka Turnkey"`: the spaces a name is saved with. */
export const tidyCompanyName = (value: string): string => value.trim().replace(/\s+/g, " ");

export const companyNameSchema = z.string().transform(tidyCompanyName).pipe(
    z.string()
        .min(1, "Company name is required")
        .min(COMPANY_NAME_MIN_LENGTH, `Use at least ${COMPANY_NAME_MIN_LENGTH} characters.`)
        .max(COMPANY_NAME_MAX_LENGTH, `Use at most ${COMPANY_NAME_MAX_LENGTH} characters.`)
        .refine(value => !REFUSED_COMPANY_NAME_CHARS_REGEX.test(value), "A company name cannot contain < or >, or hidden control characters."),
);

/** A company's nickname: required by both apps' forms, 2–40 characters (decision 32; the table holds 40). */
export const COMPANY_NICKNAME_MAX_LENGTH = 40;
export const companyNicknameSchema = z.string().trim()
    .min(1, "Nickname is required")
    .min(2, "Use at least 2 characters.")
    .max(COMPANY_NICKNAME_MAX_LENGTH, `Use at most ${COMPANY_NICKNAME_MAX_LENGTH} characters.`);
